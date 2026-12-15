from pathlib import Path

from rdp_shelf.app import main

# PyInstaller собирает все модули приложения и Qt в один каталог/файл.
raise SystemExit(main())
