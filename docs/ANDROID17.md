# Android 17 notes for Tinydroid

This fork ports Tinydroid from Android 11 / API 30 to Android **17 / API 37**.
It keeps the same runtime model, but feeds the framework a newer system image
and adapts the Java services and native hooks to the Android 17 ABI.

## Source image

The port is developed against a clean AOSP Android 17 Cuttlefish image:

- targets: `aosp_cf_x86_64_only_phone-userdebug` and
  `aosp_cf_arm64_only_phone-userdebug`
- `ro.build.version.release=17`, `sdk=37`, `sdk_full=37.2`
- `ro.build.version.sdk=37` in `core/src/machine.rs`
- 64-bit only (`arm64-v8a` / `x86_64`)

`tools/dev/sysroot17.py` turns an extracted Android 17 system tree into the
layout expected by `tools/mkimage.py`. It copies `system/`, merges optional
`system_ext` / `product` trees, unpacks the needed APEX payloads (ext4 via
`debugfs`, EROFS via `fsck.erofs`) and creates the `com.android.*` aliases used
by the image builder.

```sh
# from a directory containing x_system/system, x_system_ext and x_product
tools/dev/sysroot17.py --source-dir /path/to/android17 sysroot17

# or from an extracted /system root with optional extra trees
tools/dev/sysroot17.py --system-tree /path/to/system \
    --extra-tree /path/to/system_ext --extra-tree /path/to/product sysroot17
```

`tools/dev/feed17.sh` wraps the sysroot and image steps:

```sh
ANDROID17_SRC=/path/to/android17 tools/dev/feed17.sh
```

## What changed for API 37

- `core/src/machine.rs`: Android 17 properties and device setup.
- `java/tinydroid/*`: updated hidden framework and AIDL signatures, including
  window sessions, package/activity services, input, display and storage.
- `core/src/fw/*`: Android 17 native hooks for compact strings, fonts and
  colour spaces, `FileDescriptor`, `Bitmap`, `RecordingCanvas`, `BLASTBufferQueue`,
  `DisplayEventReceiver`, `SurfaceControl` and the hardware renderer.
- `core/src/natives/*`: `Unsafe`, `StringFactory`, dex-loader and
  `ApplicationSharedMemory` compatibility.
- `tools/mkimage.py`: API 37 jar selection, `--min-api 37`, and Android 17
  font/resource handling.

## Status

The Android 17 image boots, starts the system services, launches the home
screen and renders it. The remaining work is mostly optional framework natives
and broader app compatibility testing.
