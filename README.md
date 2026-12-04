# **Lunar Kitchen for Linux**

## Information

This kitchen only currently supports debian based linux distributions and so modifications to the code may be required for other distributions.

## Prepare:

Update Dependencies:

     sudo apt update && sudo apt upgrade -y
     sudo apt install android-sdk-libsparse-utils simg2img -y

Download The Kitchen:

	 git clone -b stable https://github.com/XhakaTK/lunar-kitchen.git
	 cd lunar-kitchen

How To Use (Terminal):

	 ./start.sh

How To Use (GUI - interface grafica com logo):

	 sudo apt install python3 python3-tk -y
	 ./gui.sh

- The GUI opens a dark dashboard with sidebar navigation for Workspace,
  Projects, Files, Unpack, Repack, and Tools. Project creation/selection,
  file import/browsing, image-type detection, and super-image extraction are
  coordinated by Python without terminal prompts. Other existing image
  workflows still use their legacy helper scripts and have not yet been ported.

- Image-type detection and the project file browser are inspired by the
  workflow in [MIO-KITCHEN-SOURCE](https://github.com/ColdWindScholar/MIO-KITCHEN-SOURCE).

- This will list all of the available options within Lunar Kitchen
- It is recommended to first Create a New Project
- Then Unpack any images
- Edit the data
- Then Repack those image

