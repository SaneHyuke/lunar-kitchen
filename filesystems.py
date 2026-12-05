"""Build Android partition images from a directory tree.

The helpers here only orchestrate the system tools and write the requested
output image. They never mount or modify the source directory.
"""
import os
import shutil
import subprocess
from pathlib import Path

PARTITIONS = ("system", "vendor", "product", "odm")
FILESYSTEMS = ("erofs", "ext4", "f2fs")
COMPRESSIONS = ("lz4hc", "lz4", "zstd", "deflate", "none")

TOOLS = {
    "erofs": ("mkfs.erofs",),
    "ext4": ("mkfs.ext4",),
    "f2fs": ("mkfs.f2fs", "sload.f2fs"),
}

MIN_SIZE_MB = {"erofs": 0, "ext4": 64, "f2fs": 64}
MAX_SIZE_MB = 32768


def _normalize_partition(partition):
    value = str(partition or "").strip().lower()
    if value not in PARTITIONS:
        raise ValueError(
            "Unsupported partition. Choose one of: " + ", ".join(PARTITIONS) + "."
        )
    return value


def _normalize_filesystem(filesystem):
    value = str(filesystem or "").strip().lower()
    if value not in FILESYSTEMS:
        raise ValueError(
            "Unsupported filesystem. Choose one of: " + ", ".join(FILESYSTEMS) + "."
        )
    return value


def tools_status():
    """Return the resolved path (or None) for every tool of every filesystem."""
    status = {}
    for filesystem, tools in TOOLS.items():
        status[filesystem] = {tool: shutil.which(tool) for tool in tools}
    return status


def available_filesystems():
    return [
        filesystem for filesystem, tools in tools_status().items()
        if all(tools.values())
    ]


def missing_tools(filesystem):
    filesystem = _normalize_filesystem(filesystem)
    return [tool for tool, path in tools_status()[filesystem].items() if not path]


def source_size_bytes(source_dir):
    source = Path(source_dir)
    if not source.is_dir():
        raise FileNotFoundError(f"Source directory does not exist: {source}")
    total = 0
    for path in source.rglob("*"):
        try:
            if path.is_file() or path.is_symlink():
                total += path.lstat().st_size
        except OSError:
            continue
    return total


def estimate_size_mb(source_dir, filesystem, overhead=1.3, slack_mb=8):
    """Estimate a safe image size for filesystems that need a pre-sized file."""
    filesystem = _normalize_filesystem(filesystem)
    used = source_size_bytes(source_dir)
    estimate = int((used * overhead) / (1024 * 1024)) + slack_mb
    return max(MIN_SIZE_MB[filesystem], estimate)


def _validate_size(size_mb):
    if size_mb is None:
        return None
    if isinstance(size_mb, bool):
        raise ValueError("Size must be a number of megabytes.")
    try:
        value = int(size_mb)
    except (TypeError, ValueError):
        raise ValueError("Size must be a number of megabytes.") from None
    if not 1 <= value <= MAX_SIZE_MB:
        raise ValueError(f"Size must be between 1 and {MAX_SIZE_MB} MB.")
    return value


def _reserve_image(path, size_mb):
    with path.open("wb") as image:
        image.truncate(size_mb * 1024 * 1024)


def _run(command, on_line=None, on_process=None):
    process = subprocess.Popen(
        [str(part) for part in command],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )
    if on_process:
        on_process(process)
    try:
        if process.stdout:
            with process.stdout:
                for line in process.stdout:
                    if on_line:
                        on_line(line.rstrip())
        code = process.wait()
    finally:
        if on_process:
            on_process(None)
    if code:
        raise RuntimeError(
            f"{Path(str(command[0])).name} failed with exit code {code}."
        )


def _erofs_command(tool, label, compression, level, output, source):
    command = [tool]
    if compression != "none":
        if compression in ("lz4hc", "zstd", "deflate"):
            command.append(f"-z{compression},level={level}")
        else:
            command.append(f"-z{compression}")
    command.extend(["-L", label, str(output), str(source)])
    return command


def build_filesystem(
    partition,
    filesystem,
    source_dir,
    output_path,
    size_mb=None,
    compression="lz4hc",
    level=9,
    overwrite=False,
    on_line=None,
    on_process=None,
):
    """Build ``<partition>`` image from ``source_dir`` using ``filesystem``."""
    partition = _normalize_partition(partition)
    filesystem = _normalize_filesystem(filesystem)
    compression = str(compression or "none").strip().lower()
    if compression not in COMPRESSIONS:
        raise ValueError(
            "Unsupported compression. Choose one of: " + ", ".join(COMPRESSIONS) + "."
        )
    try:
        level = int(level)
    except (TypeError, ValueError):
        level = 9
    level = max(0, min(12, level))

    source = Path(source_dir).expanduser()
    output = Path(output_path).expanduser()
    if not source.is_dir() or source.is_symlink():
        raise FileNotFoundError(f"Source directory does not exist: {source}")
    if not output.parent.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {output.parent}")
    if output.exists() and not overwrite:
        raise FileExistsError(f"Output image already exists: {output}")
    if output.exists() and output.is_dir():
        raise IsADirectoryError(f"Output path is a directory: {output}")
    size_mb = _validate_size(size_mb)

    tools = tools_status()[filesystem]
    missing = [tool for tool, path in tools.items() if not path]
    if missing:
        raise FileNotFoundError(
            f"Missing tools for {filesystem}: {', '.join(missing)}."
        )

    label = (partition or "system")[:15]
    existed = output.exists()
    try:
        if filesystem == "erofs":
            if on_line:
                on_line(f"Building EROFS image from {source}...")
            _run(
                _erofs_command(
                    tools["mkfs.erofs"], label, compression, level, output, source
                ),
                on_line,
                on_process,
            )
        elif filesystem == "ext4":
            if size_mb is None:
                size_mb = estimate_size_mb(source, "ext4")
            if on_line:
                on_line(
                    f"Creating {size_mb} MB EXT4 image and copying {source}..."
                )
            _reserve_image(output, size_mb)
            _run(
                [
                    tools["mkfs.ext4"],
                    "-F",
                    "-L",
                    label,
                    "-m",
                    "0",
                    "-d",
                    str(source),
                    str(output),
                ],
                on_line,
                on_process,
            )
        else:
            if size_mb is None:
                size_mb = estimate_size_mb(source, "f2fs")
            if on_line:
                on_line(
                    f"Creating {size_mb} MB F2FS image and loading {source}..."
                )
            _reserve_image(output, size_mb)
            _run(
                [tools["mkfs.f2fs"], "-f", "-l", label, str(output)],
                on_line,
                on_process,
            )
            _run(
                [tools["sload.f2fs"], "-f", str(source), "-t", "/", str(output)],
                on_line,
                on_process,
            )
    except Exception:
        if not existed:
            try:
                output.unlink()
            except OSError:
                pass
        raise

    if on_line:
        size = output.stat().st_size if output.exists() else 0
        on_line(f"Built {output.name} ({filesystem}, {size} bytes).")
    return output
