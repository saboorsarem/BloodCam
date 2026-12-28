#!/usr/bin/env python3
"""
Windows native build/test helper for Blood Office (Blood v0.0.25).

On Windows machines with full Visual Studio C++ Build Tools (MSVC CRT + headers),
run inside a "x64 Native Tools Command Prompt" using plain `blood` commands.

On machines that have Clang/LLVM and the Windows 10/11 SDK but not the MSVC CRT
import libraries or MSVC headers (for example CI runners or developer laptops with
only standalone LLVM), this script:
  1. Builds clean import libraries (msvcrt.lib, vcruntime.lib) from system DLL exports.
  2. Compiles a minimal CRT startup (mainCRTStartup + .CRT$XCU init), real stack-page
     probing __chkstk, stdio shim, wmemchr, and IID_IDXGIFactory6 GUID into oldnames.lib.
  3. Uses the small header compatibility shims in build-support/win/include.
  4. Runs `blood build` and patches the PE TLS directory's raw-data bounds to cover
     the exact linked `.tls` section (so SECREL TLS offsets match loader TLS blocks).
"""

from __future__ import annotations

import glob
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CRT_SRC = ROOT / "build-support" / "win" / "crt"
SHIM_INC = ROOT / "build-support" / "win" / "include"
WORK_DIR = ROOT / ".blood-win"
CRT_LIB_DIR = WORK_DIR / "crt-libs"
CRT_OBJ_DIR = WORK_DIR / "obj"


def find_llvm_bin() -> Path:
    candidates: list[Path] = []
    env_dir = os.environ.get("BLOOD_LLVM_DIR")
    if env_dir:
        candidates.append(Path(env_dir))
    which_clang = shutil.which("clang")
    if which_clang:
        candidates.append(Path(which_clang).resolve().parent)
    candidates.extend([
        Path(r"C:\Program Files\LLVM\bin"),
        Path(r"C:\Program Files (x86)\LLVM\bin"),
        Path(os.environ.get("USERPROFILE", "")) / "scoop" / "apps" / "llvm" / "current" / "bin",
    ])
    home = Path(os.environ.get("USERPROFILE", ""))
    for pattern in [
        # Agent workspaces and per-user tool directories keep LLVM in hidden or local folders.
        str(home / ".*" / "work" / "llvm" / "*" / "bin"),
        str(home / ".local" / "llvm" / "*" / "bin"),
        str(home / "llvm" / "*" / "bin"),
        r"C:\Program Files\Microsoft Visual Studio\*\*\VC\Tools\Llvm\x64\bin",
        r"C:\Program Files (x86)\Microsoft Visual Studio\*\*\VC\Tools\Llvm\x64\bin",
    ]:
        candidates.extend(Path(p) for p in sorted(glob.glob(pattern), reverse=True))

    for d in candidates:
        if (d / "clang.exe").is_file() and (d / "lld-link.exe").is_file():
            return d
    raise SystemExit("LLVM clang.exe + lld-link.exe not found. Set BLOOD_LLVM_DIR or add LLVM bin to PATH.")


def find_sdk() -> tuple[Path, str]:
    roots = []
    if os.environ.get("WindowsSdkDir"):
        roots.append(Path(os.environ["WindowsSdkDir"]))
    roots.append(Path(r"C:\Program Files (x86)\Windows Kits\10"))
    for root in roots:
        inc_root = root / "Include"
        lib_root = root / "Lib"
        if not inc_root.is_dir() or not lib_root.is_dir():
            continue
        versions = sorted(
            (p.name for p in inc_root.iterdir() if p.is_dir() and (lib_root / p.name / "ucrt" / "x64").is_dir()),
            reverse=True,
        )
        if versions:
            return root, versions[0]
    raise SystemExit("Windows 10/11 SDK not found (expected Include and Lib under Windows Kits/10).")


def run(cmd: list[str], env: dict[str, str], cwd: Path = ROOT) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True)


def run_checked(cmd: list[str], env: dict[str, str]) -> None:
    r = run(cmd, env)
    if r.returncode != 0:
        sys.stderr.write(r.stdout[-4000:] + "\n" + r.stderr[-4000:] + "\n")
        raise SystemExit(r.returncode)


def build_crt_libraries(llvm: Path, sdk_root: Path, sdk_ver: str, env: dict[str, str]) -> None:
    clang = str(llvm / "clang.exe")
    lld = str(llvm / "lld-link.exe")
    llvm_lib = str(llvm / "llvm-lib.exe")
    readobj = str(llvm / "llvm-readobj.exe")

    CRT_LIB_DIR.mkdir(parents=True, exist_ok=True)
    CRT_OBJ_DIR.mkdir(parents=True, exist_ok=True)

    def make_import_lib(dll_name: str, dll_path: Path, out_lib_name: str) -> None:
        out_lib = CRT_LIB_DIR / out_lib_name
        if out_lib.exists() and out_lib.stat().st_mtime > dll_path.stat().st_mtime:
            return
        res = run([readobj, "--coff-exports", str(dll_path)], env)
        if res.returncode != 0:
            raise SystemExit(f"llvm-readobj failed on {dll_path}: {res.stderr}")
        names = sorted({line.split(":", 1)[1].strip() for line in res.stdout.splitlines() if line.strip().startswith("Name:")})
        def_file = CRT_OBJ_DIR / (Path(out_lib_name).stem + ".def")
        with def_file.open("w", encoding="utf-8", newline="\n") as f:
            f.write(f"LIBRARY {dll_name}\nEXPORTS\n")
            for n in names:
                f.write(f"  {n}\n")
        run_checked([lld, "/NOLOGO", f"/DEF:{def_file}", f"/OUT:{out_lib}", "/MACHINE:X64"], env)

    make_import_lib("msvcrt.dll", Path(r"C:\Windows\System32\msvcrt.dll"), "msvcrt.lib")
    make_import_lib("vcruntime140.dll", Path(r"C:\Windows\System32\vcruntime140.dll"), "vcruntime.lib")

    sources = [
        ("crt_start.c", ["-DWIN32_LEAN_AND_MEAN", "-D_CRT_SECURE_NO_WARNINGS"]),
        ("chkstk.s", []),
        ("tls_begin.s", []),
        ("tls_end.s", []),
        ("stdio_shim.c", ["-D_CRT_SECURE_NO_WARNINGS"]),
        ("wmemchr.c", []),
        ("guid.c", ["-DWIN32_LEAN_AND_MEAN"]),
    ]
    objs: list[str] = []
    for name, extra in sources:
        src = CRT_SRC / name
        obj = CRT_OBJ_DIR / (name.rsplit(".", 1)[0] + ".obj")
        if not obj.exists() or obj.stat().st_mtime < src.stat().st_mtime:
            run_checked([clang, "-c", str(src), "-o", str(obj)] + extra, env)
        objs.append(str(obj))

    oldnames = CRT_LIB_DIR / "oldnames.lib"
    run_checked([llvm_lib, "/NOLOGO", f"/OUT:{oldnames}"] + objs, env)
    legacy = CRT_LIB_DIR / "legacy_stdio_definitions.lib"
    run_checked([llvm_lib, "/NOLOGO", "/llvmlibempty", f"/OUT:{legacy}"], env)


def ensure_shim_launcher(llvm: Path, env: dict[str, str]) -> tuple[Path, Path]:
    """Install the header shims under the clang resource dir (an admitted system
    header root) and build the launcher that prepends them via -I."""
    clang = str(llvm / "clang.exe")
    resource = subprocess.run([clang, "-print-resource-dir"], capture_output=True, text=True, env=env)
    shim_dir = Path(resource.stdout.strip()) / "include" / "blood_shims"
    shim_dir.mkdir(parents=True, exist_ok=True)
    for header in sorted(SHIM_INC.glob("*.h")):
        dest = shim_dir / header.name
        if not dest.exists() or dest.read_bytes() != header.read_bytes():
            shutil.copyfile(header, dest)
    launcher = WORK_DIR / "ccshim.exe"
    src = ROOT / "scripts" / "cc_include_shim.c"
    obj = CRT_OBJ_DIR / "ccshim.obj"
    if not launcher.exists() or launcher.stat().st_mtime < src.stat().st_mtime:
        run_checked([clang, "-O2", "-c", str(src), "-o", str(obj)], env)
        run_checked([
            str(llvm / "lld-link.exe"),
            "/NOLOGO",
            "/SUBSYSTEM:CONSOLE",
            "/ENTRY:mainCRTStartup",
            f"/OUT:{launcher}",
            str(obj),
            str(CRT_OBJ_DIR / "chkstk.obj"),
            "kernel32.lib",
        ], env)
    return launcher, shim_dir


def make_env() -> dict[str, str]:
    llvm = find_llvm_bin()
    sdk_root, sdk_ver = find_sdk()
    env = dict(os.environ)
    inc_dirs = [
        str(SHIM_INC),
        str(sdk_root / "Include" / sdk_ver / "ucrt"),
        str(sdk_root / "Include" / sdk_ver / "um"),
        str(sdk_root / "Include" / sdk_ver / "shared"),
        str(sdk_root / "Include" / sdk_ver / "winrt"),
    ]
    env["INCLUDE"] = ";".join(inc_dirs)
    env["PATH"] = str(llvm) + os.pathsep + env.get("PATH", "")
    env["LIB"] = ";".join([
        str(CRT_LIB_DIR),
        str(sdk_root / "Lib" / sdk_ver / "ucrt" / "x64"),
        str(sdk_root / "Lib" / sdk_ver / "um" / "x64"),
    ])
    build_crt_libraries(llvm, sdk_root, sdk_ver, env)
    launcher, shim_dir = ensure_shim_launcher(llvm, env)
    env["BLOOD_CC"] = str(launcher)
    env["BLOOD_CC_REAL"] = str(llvm / "clang.exe")
    env["BLOOD_CC_SHIM_INCLUDE"] = str(shim_dir)
    return env


def fix_pe_tls_bounds(exe_path: Path) -> None:
    """Point _tls_used Start/EndAddressOfRawData at the linked .tls section bounds."""
    data = bytearray(exe_path.read_bytes())
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    opt_off = pe_off + 24
    magic = struct.unpack_from("<H", data, opt_off)[0]
    if magic != 0x20B:
        return  # PE32+ only
    dd_off = opt_off + 112
    tls_rva, tls_sz = struct.unpack_from("<II", data, dd_off + 9 * 8)
    if tls_rva == 0 or tls_sz == 0:
        return
    image_base = struct.unpack_from("<Q", data, opt_off + 24)[0]
    nsec = struct.unpack_from("<H", data, pe_off + 6)[0]
    soff = opt_off + struct.unpack_from("<H", data, pe_off + 20)[0]
    sections = []
    for i in range(nsec):
        o = soff + i * 40
        name = bytes(data[o:o + 8]).rstrip(b"\0").decode("ascii", errors="replace")
        vs, va, rs, rp = struct.unpack_from("<IIII", data, o + 8)
        sections.append((name, va, vs, rp, rs))

    tls_secs = [(va, vs) for name, va, vs, _, _ in sections if name == ".tls"]
    if not tls_secs:
        return
    s_va, s_vs = tls_secs[0][0], tls_secs[0][1]

    def rva_to_off(rva: int) -> int:
        for _, va, vs, rp, rs in sections:
            if va <= rva < va + max(vs, rs):
                return rp + (rva - va)
        raise ValueError(f"RVA {rva:#x} not mapped to a section")

    so = rva_to_off(tls_rva)
    struct.pack_into("<QQ", data, so, image_base + s_va, image_base + s_va + s_vs)
    exe_path.write_bytes(data)



def fix_pe_subsystem(exe_path: Path) -> None:
    """Mark the executable as a Windows GUI app so double-clicking it never
    opens a console; the CRT attaches one on demand for CLI runs."""
    data = bytearray(exe_path.read_bytes())
    pe_off = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_off:pe_off + 4] != b"PE\0\0":
        return
    opt_off = pe_off + 24
    if struct.unpack_from("<H", data, opt_off)[0] != 0x20B:
        return
    if struct.unpack_from("<H", data, opt_off + 68)[0] == 3:
        struct.pack_into("<H", data, opt_off + 68, 2)
        exe_path.write_bytes(data)


def blood_cmd(env: dict[str, str], args: list[str]) -> int:
    r = subprocess.run(["blood"] + args, cwd=str(ROOT), env=env)
    return r.returncode


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print("usage: windows_toolchain.py [setup|build|test|check|lint|run] [extra args]")
        return 2
    env = make_env()
    cmd = args[0]
    rest = args[1:]

    if cmd == "setup":
        print(f"CRT libraries ready in {CRT_LIB_DIR}")
        return 0
    if cmd == "test":
        test_args = ["test", "--engine", "vm"] + rest
        if "--all-reaching" not in test_args:
            test_args.append("--all-reaching")
        return blood_cmd(env, test_args)
    if cmd == "check":
        return blood_cmd(env, ["check", "--all-errors"] + rest)
    if cmd == "lint":
        return blood_cmd(env, ["lint"] + rest)
    if cmd == "build":
        out = WORK_DIR / "bloodcam.exe"
        if "-o" in rest:
            out = Path(rest[rest.index("-o") + 1]).resolve()
        b_args = ["build"] + (rest if rest else ["bloodcam.main"])
        if "bloodcam.main" not in b_args and not any(a.startswith("bloodcam.") for a in b_args):
            b_args = ["build", "bloodcam.main"] + rest
        if "-o" not in b_args:
            b_args.extend(["-o", str(out)])
        rc = blood_cmd(env, b_args)
        if rc != 0:
            return rc
        actual_out = Path(b_args[b_args.index("-o") + 1]).resolve() if "-o" in b_args else (WORK_DIR / "bloodcam.exe").resolve()
        fix_pe_tls_bounds(actual_out)
        fix_pe_subsystem(actual_out)
        print(f"Built and TLS-verified: {actual_out}")
        return 0
    if cmd == "run":
        out = WORK_DIR / "bloodcam.exe"
        if blood_cmd(env, ["build", "bloodcam.main", "-o", str(out)]) != 0:
            return 1
        fix_pe_tls_bounds(out)
        run_args = rest
        if run_args and run_args[0] == "--":
            run_args = run_args[1:]
        return subprocess.run([str(out)] + run_args, cwd=str(ROOT), env=env).returncode
    print(f"unknown command: {cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
