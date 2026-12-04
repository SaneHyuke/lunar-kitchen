"""Python-native project and image helpers for Lunar Kitchen."""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


PROJECT_NAME_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,62}\Z")
PROJECT_AREAS = ("Input", "Build", "Output")


def project_names(projects_dir):
    root = Path(projects_dir)
    if not root.is_dir():
        return []
    return sorted(
        entry.name for entry in root.iterdir()
        if entry.is_dir() and not entry.is_symlink() and not entry.name.startswith(".")
    )


def _project_path(projects_dir, name):
    if not isinstance(name, str) or not PROJECT_NAME_PATTERN.fullmatch(name):
        raise ValueError("Project names may contain letters, numbers, dots, dashes, and underscores.")
    root = Path(projects_dir).resolve()
    path = root / name
    if path.parent != root:
        raise ValueError("Invalid project path.")
    return path


def create_project(projects_dir, name):
    path = _project_path(projects_dir, name)
    if path.exists():
        raise FileExistsError(f"Project already exists: {name}")
    path.mkdir(parents=True)
    try:
        for area in PROJECT_AREAS:
            (path / area).mkdir()
    except OSError:
        shutil.rmtree(path)
        raise
    return path


def select_project(projects_dir, project_file, name):
    path = _project_path(projects_dir, name)
    if not path.is_dir() or path.is_symlink():
        raise FileNotFoundError(f"Project does not exist: {name}")
    marker = Path(project_file)
    marker.parent.mkdir(parents=True, exist_ok=True)
    temporary = marker.with_name(f".{marker.name}.tmp")
    temporary.write_text(f"{name}\n", encoding="utf-8")
    os.replace(temporary, marker)


def _mounted_below(path):
    mounts_file = Path("/proc/self/mounts")
    if not mounts_file.is_file():
        return False
    root = path.resolve()
    escapes = (("\\040", " "), ("\\011", "\t"), ("\\134", "\\"))
    with mounts_file.open(encoding="utf-8") as mounts:
        for line in mounts:
            fields = line.split()
            if len(fields) < 2:
                continue
            mountpoint = fields[1]
            for escaped, value in escapes:
                mountpoint = mountpoint.replace(escaped, value)
            mounted_path = Path(mountpoint)
            try:
                mounted_path.relative_to(root)
            except ValueError:
                continue
            return True
    return False


def delete_project(projects_dir, project_file, name):
    path = _project_path(projects_dir, name)
    if not path.is_dir() or path.is_symlink():
        raise FileNotFoundError(f"Project does not exist: {name}")
    if _mounted_below(path):
        raise OSError("Unmount this project's partitions before deleting it.")
    shutil.rmtree(path)
    marker = Path(project_file)
    try:
        selected = marker.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        selected = None
    if selected == name:
        marker.write_text("", encoding="utf-8")


def image_type(file_path):
    path = Path(file_path)
    with path.open("rb") as image:
        header = image.read(4096)
    if header.startswith(b"\x3a\xff\x26\xed"):
        return "Android sparse image"
    if header.startswith(b"ANDROID!"):
        return "Android boot image"
    if header.startswith(b"AVB0"):
        return "AVB vbmeta image"
    if header.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        return "ZIP archive"
    if header[0x438:0x43A] == b"\x53\xef":
        return "EXT4 filesystem image"
    if header[0x400:0x404] == b"\x10\x20\xf5\xf2":
        return "F2FS filesystem image"
    if header[0x400:0x404] == b"\xe2\xe1\xf5\xe0":
        return "EROFS filesystem image"
    if header.startswith((b"070701", b"070702", b"070707")):
        return "CPIO archive"
    if len(header) >= 262 and header[257:262] == b"ustar":
        return "TAR archive"
    return "Unknown image type"


def list_project_files(project_dir):
    root = Path(project_dir)
    files = []
    for area in PROJECT_AREAS:
        area_root = root / area
        if not area_root.is_dir():
            continue
        for current, directories, filenames in os.walk(area_root, followlinks=False):
            current_path = Path(current)
            directories[:] = sorted(
                name for name in directories
                if not (current_path / name).is_symlink()
            )
            for name in sorted(directories + filenames):
                path = current_path / name
                if path.is_symlink():
                    continue
                relative_path = path.relative_to(root)
                is_directory = path.is_dir()
                try:
                    size = path.stat().st_size if not is_directory else None
                    kind = "Folder" if is_directory else image_type(path)
                except OSError:
                    size = None
                    kind = "Unreadable"
                files.append({
                    "path": path,
                    "area": area,
                    "name": relative_path.as_posix(),
                    "type": kind,
                    "size": size,
                    "is_directory": is_directory,
                })
    return files


def import_files(project_dir, source_paths, area):
    if area not in PROJECT_AREAS:
        raise ValueError("Files can only be imported into Input, Build, or Output.")
    destination_dir = Path(project_dir) / area
    destination_dir.mkdir(parents=True, exist_ok=True)
    copied = []
    for source in source_paths:
        source_path = Path(source)
        if not source_path.is_file():
            raise FileNotFoundError(f"File does not exist: {source_path}")
        destination = destination_dir / source_path.name
        if destination.exists():
            stem, suffix = source_path.stem, source_path.suffix
            index = 2
            while destination.exists():
                destination = destination_dir / f"{stem} ({index}){suffix}"
                index += 1
        shutil.copy2(source_path, destination)
        copied.append(destination)
    return copied


def remove_project_file(project_dir, relative_path):
    root = Path(project_dir).resolve()
    candidate = root / relative_path
    if candidate.is_symlink():
        raise ValueError("Invalid project file.")
    path = candidate.resolve()
    if path == root or root not in path.parents:
        raise ValueError("Invalid project file.")
    if path.is_dir():
        path.rmdir()
    else:
        path.unlink()


def _run_tool(command, on_line=None, on_process=None):
    process = subprocess.Popen(
        command,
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
            for line in process.stdout:
                if on_line:
                    on_line(line.rstrip())
        return_code = process.wait()
    finally:
        if on_process:
            on_process(None)
    if return_code:
        tool_name = Path(command[0]).name
        raise RuntimeError(f"{tool_name} failed with exit code {return_code}.")


def unpack_super_image(
    source_path,
    project_dir,
    lpunpack_path,
    simg2img_path=None,
    on_line=None,
    on_process=None,
):
    source = Path(source_path)
    if not source.is_file():
        raise FileNotFoundError(f"Image does not exist: {source}")
    if not Path(lpunpack_path).is_file():
        raise FileNotFoundError(f"lpunpack was not found: {lpunpack_path}")
    is_sparse = image_type(source) == "Android sparse image"
    converter = (simg2img_path or shutil.which("simg2img")) if is_sparse else None
    if is_sparse and not converter:
        raise FileNotFoundError("simg2img was not found. Install android-sdk-libsparse-utils.")

    project = Path(project_dir)
    input_dir = project / "Input"
    build_dir = project / "Build"
    output_dir = project / "Output"
    for directory in (input_dir, build_dir, output_dir):
        directory.mkdir(parents=True, exist_ok=True)

    raw_image = input_dir / "super.img.raw"
    if raw_image.exists():
        raise FileExistsError(f"Refusing to overwrite existing image: {raw_image}")
    input_copy = import_files(project, [source], "Input")[0]

    if is_sparse:
        if on_line:
            on_line("Converting sparse super image to raw format...")
        _run_tool([str(converter), str(input_copy), str(raw_image)], on_line, on_process)
    else:
        if on_line:
            on_line("Copying raw super image into the project...")
        shutil.copy2(input_copy, raw_image)

    with tempfile.TemporaryDirectory(prefix=".super-unpack-", dir=build_dir) as temporary:
        if on_line:
            on_line("Extracting dynamic partitions...")
        _run_tool(
            [str(lpunpack_path), str(raw_image), temporary],
            on_line,
            on_process,
        )
        partitions = sorted(
            path for path in Path(temporary).iterdir()
            if path.is_file() and not path.is_symlink()
        )
        if not partitions:
            raise RuntimeError("lpunpack completed without producing partition files.")
        conflicts = [output_dir / path.name for path in partitions
                     if (output_dir / path.name).exists()]
        if conflicts:
            names = ", ".join(path.name for path in conflicts)
            raise FileExistsError(f"Output already contains: {names}")
        for partition in partitions:
            partition.replace(output_dir / partition.name)
    if on_line:
        on_line(f"Extracted {len(partitions)} partition image(s) to Output.")
    return [output_dir / path.name for path in partitions]
