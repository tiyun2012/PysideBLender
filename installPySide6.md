D:\Blender\build_windows_x64_vc18_Release\bin\5.2\python
D:\Blender\build_windows_x64_vc18_Release\bin\5.2\python\Lib\site-packages

So we should install PySide6 into:

D:\Blender\build_windows_x64_vc18_Release\bin\5.2\python\Lib\site-packages
1. First check Python version

In Blender's Python Console:

import sys
print(sys.version)
print(sys.executable)

You should see Python 3.13.x and something similar to:

D:\Blender\build_windows_x64_vc18_Release\bin\5.2\python\bin\python.exe
2. Check whether pip exists

Run:

import pip
print(pip.__version__)

If that works, don't install anything yet. We can directly use Blender's Python executable from Windows.

Open Command Prompt and run:

"D:\Blender\build_windows_x64_vc18_Release\bin\5.2\python\bin\python.exe" -m pip --version

Then:

"D:\Blender\build_windows_x64_vc18_Release\bin\5.2\python\bin\python.exe" -m pip install PySide6
3. Verify inside Blender

Restart your custom Blender, then run:

import PySide6
print(PySide6.__version__)

from PySide6 import QtWidgets
print("PySide6 OK")

If successful, you should get something like:

6.x.x
PySide6 OK
One important point

Because this is your source-built Blender, I would actually like to check your exact Python executable before you install. Your site-packages path is known, but the Python executable location can vary slightly between Blender build configurations.

Please run this in Blender:

import sys
print(sys.executable)
print(sys.version)