#!/usr/bin/env python3
"""Extract an Android 17 Android 17/Cuttlefish system tree into a Tinydroid sysroot.

Examples:
  # from our decrypted Android 17 generation-15 extraction (x_system/system etc.)
  tools/dev/sysroot17.py --android17-dir /tmp/opencode/gen15 sysroot17

  # from an already extracted system partition/root (a folder containing apex/,
  # framework/, build.prop, ...)
  tools/dev/sysroot17.py --system-tree /tmp/opencode/gen15/x_system/system sysroot17

The output has the same layout as tools/dev/sysroot.py: SYS/system/...,
SYS/apex/<module>/... and SYS/NOTICE.txt.  APEX modules are unpacked from
system/apex/*.apex; both ext4 and EROFS payloads are supported (debugfs or
fsck.erofs). Google Pixel modules are aliased to the com.android.* names the
Android 11 build scripts look for (com.google.android.art -> com.android.art).
"""
import argparse
import gzip
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

# Modules Tinydroid's Android 11 image builder currently asks for.
WANTED = {
    "com.android.art", "com.android.runtime", "com.android.conscrypt",
    "com.android.i18n", "com.android.media", "com.android.mediaprovider",
    "com.android.os.statsd", "com.android.permission", "com.android.sdkext",
    "com.android.tethering", "com.android.wifi", "com.android.tzdata",
}
# Google-flavoured Pixel images rename several AOSP APEX packages.
ALIASES = {
    "com.google.android.art": "com.android.art",
    "com.google.android.conscrypt": "com.android.conscrypt",
    "com.google.android.media": "com.android.media",
    "com.google.android.mediaprovider": "com.android.mediaprovider",
    "com.google.android.os.statsd": "com.android.os.statsd",
    "com.google.android.permission": "com.android.permission",
    "com.google.android.sdkext": "com.android.sdkext",
    "com.google.android.tethering": "com.android.tethering",
    "com.google.android.wifi": "com.android.wifi",
    "com.google.android.tzdata6": "com.android.tzdata",
    "com.google.android.tzdata": "com.android.tzdata",
    "com.android.tzdata6": "com.android.tzdata",
}


def manifest_name(z):
    m = z.read("apex_manifest.pb")
    # protobuf field 1 (name), length-delimited: tag 0x0a, varint length, bytes
    if not m or m[0] != 0x0A:
        raise RuntimeError("unexpected apex_manifest.pb")
    i = 1
    shift = 0
    n = 0
    while True:
        b = m[i]
        i += 1
        n |= (b & 0x7F) << shift
        if not b & 0x80:
            break
        shift += 7
    return m[i:i + n].decode()


def has_tool(name):
    return shutil.which(name) is not None


def extract_payload(payload, dest, erofs_tool=None):
    os.makedirs(dest, exist_ok=True)
    with open(payload, "rb") as f:
        magic = f.read(4)
    # ext4 magic 0xEF53 at offset 0x438, erofs magic 0xE0F5E1E2 at 1024
    if erofs_tool and magic and _is_erofs(payload):
        subprocess.run([erofs_tool, "--extract=" + dest, payload], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        r = subprocess.run(["debugfs", "-R", f"rdump / {dest}", payload],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        if r.returncode:
            raise RuntimeError("debugfs failed: " + r.stderr[-400:])
        # rdump may create a payload.img-* subfolder? It extracts / with names directly.


def _is_erofs(path):
    with open(path, "rb") as f:
        f.seek(1024)
        return f.read(4) == b"\xe2\xe1\xf5\xe0"


def copy_tree(src, dst, missing_only=False):
    """Copy an extracted partition root into dst (follows internal links)."""
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        target_root = dst if rel == "." else os.path.join(dst, rel)
        os.makedirs(target_root, exist_ok=True)
        for d in dirs:
            s = os.path.join(root, d)
            t = os.path.join(target_root, d)
            if not os.path.lexists(t):
                os.makedirs(t, exist_ok=True)
        for f in files:
            s = os.path.join(root, f)
            t = os.path.join(target_root, f)
            if missing_only and os.path.lexists(t):
                continue
            try:
                if not os.path.lexists(t):
                    if os.path.islink(s) and os.path.exists(s):
                        os.symlink(os.readlink(s), t)
                    elif os.path.islink(s):
                        os.symlink(os.readlink(s), t)
                    else:
                        shutil.copy2(s, t)
            except OSError:
                pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--android17-dir", help="extracted generation dir with x_system/system, x_system_ext, x_product")
    ap.add_argument("--system-tree", help="direct path to the /system filesystem root")
    ap.add_argument("--extra-tree", action="append", default=[], help="merge missing files from system_ext/product trees")
    ap.add_argument("--erofs", default=shutil.which("fsck.erofs"))
    args = ap.parse_args()

    if args.android17_dir:
        base = args.android17_dir
        sys_tree = os.path.join(base, "x_system", "system")
        extra = [p for p in (os.path.join(base, "x_system_ext"),
                             os.path.join(base, "x_product")) if os.path.isdir(p)]
    elif args.system_tree:
        sys_tree = args.system_tree
        extra = args.extra_tree
    else:
        sys.exit("give --android17-dir or --system-tree")
    if not os.path.isdir(sys_tree):
        sys.exit("system tree not found: " + sys_tree)

    out = os.path.abspath(args.out)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    print("copying system tree", sys_tree)
    copy_tree(sys_tree, os.path.join(out, "system"))
    for e in extra:
        print("merging missing files from", e)
        copy_tree(e, os.path.join(out, "system"), missing_only=True)

    # notice text (mkimage.py prints "no notices" if absent; use system NOTICE if present)
    notice = os.path.join(out, "NOTICE.txt")
    for cand in ("system/etc/NOTICE.xml.gz", "system/etc/NOTICE.txt"):
        p = os.path.join(out, cand)
        if cand.endswith(".gz") and os.path.exists(p):
            with gzip.open(p, "rt", encoding="utf-8", errors="replace") as i, open(notice, "w") as o:
                o.write(i.read())
            os.remove(p)
            break
    if not os.path.exists(notice):
        open(notice, "w").write("Android 17 system files from the Android 17/AOSP image.\n")

    # unpack APEX modules
    apex_dir = os.path.join(out, "system", "apex")
    mods = os.path.join(out, "apex")
    os.makedirs(mods, exist_ok=True)
    made = {}
    if os.path.isdir(apex_dir):
        for fn in sorted(os.listdir(apex_dir)):
            if not fn.endswith(".apex"):
                continue
            p = os.path.join(apex_dir, fn)
            try:
                z = zipfile.ZipFile(p)
                name = manifest_name(z)
            except Exception as exc:
                print("skip", fn, exc)
                continue
            alias = ALIASES.get(name, name)
            wanted = name in WANTED or alias in WANTED or name.startswith("com.android.") or name in ALIASES
            if not wanted:
                continue
            dest = os.path.join(mods, name)
            with tempfile.TemporaryDirectory() as td:
                payload = os.path.join(td, "apex_payload.img")
                with z.open("apex_payload.img") as i, open(payload, "wb") as o:
                    shutil.copyfileobj(i, o)
                extract_payload(payload, dest, args.erofs)
                try:
                    with z.open("assets/NOTICE.html.gz") as i, open(os.path.join(dest, "NOTICE.html.gz"), "wb") as o:
                        shutil.copyfileobj(i, o)
                except KeyError:
                    pass
            made[alias] = name
            if alias != name:
                # canonical name expected by tools/mkimage.py JARS list
                link = os.path.join(mods, alias)
                if not os.path.lexists(link):
                    os.symlink(name, link)
            print("module", name, "->", alias if alias != name else name)

    # Android 17 keeps linker64 under the runtime APEX and /system/bin/linker64
    # is an absolute symlink to /apex/...; copy the real binary for Tinydroid.
    linker = os.path.join(out, "system", "bin", "linker64")
    real_linker = os.path.join(mods, made.get("com.android.runtime", "com.android.runtime"), "bin", "linker64")
    if os.path.islink(linker) or not os.path.exists(linker):
        if os.path.exists(real_linker):
            if os.path.lexists(linker):
                os.remove(linker)
            os.makedirs(os.path.dirname(linker), exist_ok=True)
            shutil.copy2(real_linker, linker)

    missing = sorted(WANTED - set(made) - set(made.values()))
    if missing:
        print("warning: missing modules:", ", ".join(missing))
    print(f"sysroot: {out}  ({len(made)} apex modules extracted)")
    req = ["system/build.prop", "system/framework/framework.jar",
           "system/framework/framework-res.apk", "system/bin/linker64"]
    for r in req:
        if not os.path.exists(os.path.join(out, r)):
            print("warning: missing", r)


if __name__ == "__main__":
    main()
