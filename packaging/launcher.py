from pathlib import Path

from rdp_manager.app import main

# PyInstaller собирает все модули приложения и Qt в один каталог/файл.
raise SystemExit(main())
