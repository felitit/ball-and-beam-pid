# PlatformIO extra_script (yalnizca `native` ortami): host derleyicisi YOKSA zig kullanir.
# PATH'te gcc, g++ ve ar varsa hicbir sey yapmaz (PlatformIO'nun varsayilan davranisi).
#
# PlatformIO native platformu gcc/g++/ar'yi PATH'te arar; bu makinede yok. zig (PyPI `ziglang`)
# repodaki .venv icindedir. Burada .pio/zig-shims altinda gcc/g++/ar/ranlib adli ince sarmalayicilar
# uretilir ve YALNIZCA bu derleme surecinin PATH'ine eklenir (sistem PATH'i degismez). Bu yolla
# hem proje kaynaklari hem Unity kutuphanesi zig c++ / zig cc ile derlenir.
# (CC'yi dogrudan degistirmek yetmez: kutuphane ortamlari platform betiginden sonra degil,
# once kopyalanir.)
import os
import shutil
import sys
from pathlib import Path

Import("env")  # noqa: F821  (SCons tarafindan saglanir)


def _find_zig() -> str:
    root = Path(env["PROJECT_DIR"]).resolve().parent  # noqa: F821
    exe = "zig.exe" if sys.platform == "win32" else "zig"
    for cand in (root / ".venv").glob(f"**/site-packages/ziglang/{exe}"):
        return str(cand)
    found = shutil.which("zig")
    if found:
        return found
    raise SystemExit(
        "Host derleyicisi (gcc/g++/ar) ve zig bulunamadi. Tek satir kurulum (repo kokunden): "
        ".venv/Scripts/python -m pip install ziglang  (bkz. firmware/README.md)"
    )


def _write_shims(zig: str, shim_dir: Path) -> None:
    shim_dir.mkdir(parents=True, exist_ok=True)
    tools = {"gcc": "cc", "g++": "c++", "ar": "ar", "ranlib": "ranlib"}
    for name, sub in tools.items():
        if sys.platform == "win32":
            (shim_dir / f"{name}.cmd").write_text(f'@"{zig}" {sub} %*\n', encoding="ascii")
        else:
            path = shim_dir / name
            path.write_text(f'#!/bin/sh\nexec "{zig}" {sub} "$@"\n', encoding="ascii")
            path.chmod(0o755)


def _host_compiler_present() -> bool:
    return all(shutil.which(t) for t in ("gcc", "g++", "ar"))


if env["PIOENV"] == "native" and not _host_compiler_present():  # noqa: F821
    # Gercek host derleyicisi yoksa zig kullan; varsa PlatformIO'nun varsayilan davranisi korunur.
    shim_dir = Path(env["PROJECT_DIR"]) / ".pio" / "zig-shims"  # noqa: F821
    _write_shims(_find_zig(), shim_dir)
    env.PrependENVPath("PATH", str(shim_dir))  # noqa: F821
    os.environ["PATH"] = str(shim_dir) + os.pathsep + os.environ.get("PATH", "")
