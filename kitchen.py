"""Python-native project and image helpers for Lunar Kitchen."""
import gzip
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zlib
import zipfile
from pathlib import Path
from pathlib import PurePosixPath

from cache import Cache


analysis_cache = Cache()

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


def _detect_image_type(file_path):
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


def image_type(file_path):
    path = Path(file_path)
    stat = path.stat()
    key = (
        f"image-type:{path.resolve()}:{stat.st_size}:"
        f"{stat.st_mtime_ns}:{stat.st_ctime_ns}"
    )
    cached = analysis_cache.get(key)
    if cached is not None:
        return cached
    result = _detect_image_type(path)
    analysis_cache.set(key, result)
    return result


def image_info(file_path):
    path = Path(file_path)
    stat = path.stat()
    return {
        "path": str(path),
        "size": stat.st_size if path.is_file() else None,
        "type": image_type(path) if path.is_file() else "Folder",
    }


def verify_image(file_path, chunk_size=4 * 1024 * 1024):
    path = Path(file_path)
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero.")
    digests = {
        "MD5": hashlib.md5(),
        "SHA1": hashlib.sha1(),
        "SHA256": hashlib.sha256(),
    }
    with path.open("rb") as image:
        while chunk := image.read(chunk_size):
            for digest in digests.values():
                digest.update(chunk)
    return {name: digest.hexdigest() for name, digest in digests.items()}


def compress_image(input_path, output_path, action):
    source = Path(input_path)
    destination = Path(output_path)
    actions = {"gzip", "gunzip", "lz4", "unlz4"}
    if action not in actions:
        raise ValueError(f"Unsupported compression action: {action}")
    if not source.is_file():
        raise FileNotFoundError(f"Input image does not exist: {source}")
    if source.resolve() == destination.resolve():
        raise ValueError("Input and output paths must be different.")
    if not destination.parent.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {destination.parent}")

    lz4 = None
    if action in ("lz4", "unlz4"):
        lz4 = shutil.which("lz4")
        if not lz4:
            raise FileNotFoundError("lz4 was not found. Install the lz4 package.")

    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    os.close(descriptor)
    try:
        if action in ("gzip", "gunzip"):
            source_opener = gzip.open if action == "gunzip" else open
            destination_opener = gzip.open if action == "gzip" else open
            with source_opener(source, "rb") as input_file:
                with destination_opener(temporary, "wb") as output_file:
                    shutil.copyfileobj(input_file, output_file)
        else:
            command = (
                [lz4, "-z", "-f", str(source), temporary]
                if action == "lz4"
                else [lz4, "-d", "-f", str(source), temporary]
            )
            result = subprocess.run(
                command, capture_output=True, text=True, check=False
            )
            if result.returncode:
                detail = result.stderr.strip() or f"exit code {result.returncode}"
                raise RuntimeError(f"lz4 failed: {detail}")
        os.chmod(temporary, stat.S_IMODE(source.stat().st_mode) & 0o666)
        os.replace(temporary, destination)
    except (OSError, EOFError, gzip.BadGzipFile, RuntimeError, zlib.error):
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    return destination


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


def export_project(projects_dir, name, archive_path):
    project = _project_path(projects_dir, name)
    if not project.is_dir() or project.is_symlink():
        raise FileNotFoundError(f"Project does not exist: {name}")
    archive = Path(archive_path)
    if archive.resolve() == project.resolve() or project.resolve() in archive.resolve().parents:
        raise ValueError("The export archive cannot be inside the project.")
    if not archive.parent.is_dir():
        raise FileNotFoundError(f"Output directory does not exist: {archive.parent}")

    descriptor, temporary = tempfile.mkstemp(
        prefix=f".{archive.name}.", suffix=".tmp", dir=archive.parent
    )
    os.close(descriptor)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for area in PROJECT_AREAS:
                area_root = project / area
                if not area_root.is_dir() or area_root.is_symlink():
                    continue
                bundle.writestr(f"{name}/{area}/", "")
                for current, directories, filenames in os.walk(area_root, followlinks=False):
                    current_path = Path(current)
                    directories[:] = sorted(
                        folder for folder in directories
                        if not (current_path / folder).is_symlink()
                    )
                    for folder in directories:
                        folder_path = current_path / folder
                        bundle.writestr(
                            f"{name}/{folder_path.relative_to(project).as_posix()}/", ""
                        )
                    for filename in sorted(filenames):
                        file_path = current_path / filename
                        if file_path.is_symlink() or not file_path.is_file():
                            continue
                        bundle.write(
                            file_path,
                            f"{name}/{file_path.relative_to(project).as_posix()}",
                        )
        os.replace(temporary, archive)
    except Exception:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    return archive


def import_project(projects_dir, archive_path, name=None):
    archive = Path(archive_path)
    if not archive.is_file():
        raise FileNotFoundError(f"Project archive does not exist: {archive}")
    with zipfile.ZipFile(archive) as bundle:
        entries = bundle.infolist()
        if not entries:
            raise ValueError("Project archive is empty.")
        root_name = None
        safe_entries = []
        seen_files = set()
        for entry in entries:
            raw_name = entry.filename
            entry_path = PurePosixPath(raw_name)
            if (
                not raw_name
                or "\\" in raw_name
                or entry_path.is_absolute()
                or any(part in ("", ".", "..") for part in entry_path.parts)
            ):
                raise ValueError("Project archive contains an unsafe path.")
            if root_name is None:
                root_name = entry_path.parts[0]
            if entry_path.parts[0] != root_name:
                raise ValueError("Project archive must contain exactly one project.")
            if len(entry_path.parts) == 1 and entry.is_dir():
                continue
            if len(entry_path.parts) < 2 or entry_path.parts[1] not in PROJECT_AREAS:
                raise ValueError("Project archive contains files outside its workspace folders.")
            file_type = (entry.external_attr >> 16) & 0o170000
            if file_type == stat.S_IFLNK:
                raise ValueError("Project archive must not contain symbolic links.")
            relative = Path(*entry_path.parts[1:])
            if not entry.is_dir():
                if relative in seen_files:
                    raise ValueError("Project archive contains duplicate file paths.")
                seen_files.add(relative)
            safe_entries.append((entry, relative))

        if root_name is None:
            raise ValueError("Project archive does not name a project.")
        project_name = name if name is not None else root_name
        destination = _project_path(projects_dir, project_name)
        created = create_project(projects_dir, project_name)
        try:
            for entry, relative in safe_entries:
                target = created / relative
                if created.resolve() not in target.resolve().parents:
                    raise ValueError("Project archive contains an unsafe destination.")
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(entry) as source, target.open("xb") as output:
                    shutil.copyfileobj(source, output)
        except Exception:
            shutil.rmtree(destination)
            raise
    return destination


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
