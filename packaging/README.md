# AppImage для ноутбука

Сборка проверена для Linux x86_64. В AppImage входят Python, PySide6 и `cryptography`; `xfreerdp3` должен быть установлен на компьютере, где запускается приложение.

## На CachyOS

```bash
sudo pacman -S --needed python-pip freerdp
python3 -m venv --system-site-packages ~/.venv
~/.venv/bin/python -m pip install pyinstaller
curl -L https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage -o /tmp/appimagetool-x86_64.AppImage
chmod +x /tmp/appimagetool-x86_64.AppImage
bash packaging/build-appimage.sh
```

Итоговый файл: `dist/RDP-Manager-x86_64.AppImage`. Скопируйте его на ноутбук, сделайте исполняемым и запустите:

```bash
chmod +x RDP-Manager-x86_64.AppImage
./RDP-Manager-x86_64.AppImage
```

Профили и мастер-пароль в образ не включаются. На другом компьютере создаётся отдельное хранилище в `~/.config/rdp-manager/`. Перенос базы возможен только вместе с исходным мастер-паролем.

AppImage, собранный на новой CachyOS, рассчитан прежде всего на такую же или более новую систему. Для универсальных публичных релизов сборку следует выполнять в CI на более старом базовом дистрибутиве.
