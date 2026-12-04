# **Lunar Kitchen for Linux**

## Information

This kitchen only currently supports debian based linux distributions and so modifications to the code may be required for other distributions.

## Prepare:

Update Dependencies:

     sudo apt update && sudo apt upgrade -y
     sudo apt install android-sdk-libsparse-utils simg2img -y

Download The Kitchen:

	 git clone -b sanehyuke-lunar-kitchen-executable https://github.com/XhakaTK/lunar-kitchen.git
	 cd lunar-kitchen

## Run the application

The direct executable opens the graphical interface (there is no terminal menu):

     sudo apt install python3 python3-tk -y
     ./lunar-kitchen

`./gui.sh` remains available as a compatibility launcher. The GUI still uses
Bash helper scripts and the system image utilities installed above; these
runtime dependencies are not bundled into the application archive.

## Build a Linux x86_64 distribution

Build the `.tar.gz` archive on a Linux x86_64 machine:

     ./scripts/build_linux_x64.sh

The archive is written to `dist/lunar-kitchen-linux-x64.tar.gz`. Extract it and
launch the included executable:

     tar -xzf dist/lunar-kitchen-linux-x64.tar.gz
     cd lunar-kitchen
     ./lunar-kitchen

The archive includes the GUI, scripts, tools, and assets. Python 3 with
Tkinter, Bash, and the system utilities required by individual workflows must
be installed separately.

- The GUI opens a dark dashboard with sidebar navigation for Workspace,
  Projects, Files, Unpack, Repack, and Tools. Project creation/selection,
  file import/browsing, image-type detection, and super-image extraction are
  coordinated by Python without terminal prompts. Other existing image
  workflows still use their legacy helper scripts and have not yet been ported.

- Image-type detection and the project file browser are inspired by the
  workflow in [MIO-KITCHEN-SOURCE](https://github.com/ColdWindScholar/MIO-KITCHEN-SOURCE).

Recommended workflow: create or select a project, unpack an image, edit its
contents, and repack the image.

