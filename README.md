**Тестовая сборка для Samsung Galaxy A30 SM-A305FN. Не прошивайте IMG или ZIP через Odin, fastboot или Install Image.** Образ ext4 запускается из совместимого Recovery с root ADB. Android и разметку менять не нужно.

### Какой файл скачать
- [A30-Windows-Fix.zip](https://github.com/RipIDX/Green-Recovery-A30/raw/01a786f2ad45aee052ca67b6de78b3ac8ce6b89d07c5360457cdecad6dd4b611/A30-Windows-Fix.zip) — если уже есть GreenLinux-A30.img и появилась ошибка WinError 2. Распакуйте рядом с IMG с заменой файлов.
- [Полный комплект одним архивом](https://github.com/RipIDX/Green-Recovery-A30/archive/refs/heads/builds/linux-dev03.zip) — распакуйте архив ветки, откройте Join.cmd или выполните `python join.py`. Скрипт соединит восемь частей и проверит SHA-256. Распакуйте полученный GreenLinux-A30-dev03.zip. Исправление уже включено.

### Запуск
Распакуйте ZIP на ПК. Нужен Python 3.9+ с Tk. Подключите телефон в режиме Recovery с расшифрованным /data и свободными 1600 МиБ. Запустите Start-USB.cmd. Если ADB отсутствует, нажмите Y и Enter для загрузки Platform Tools с сайта Google.

По умолчанию запускается Xfce. Также доступны GNOME и Openbox. На стенде ARM64 проверены все три рабочих стола. На физическом SM-A305FN сборка не проверена. Домашняя папка временная, сеть, звук и телефония не настроены.

[Инструкция и снимки экрана](https://github.com/RipIDX/Green-Recovery-A30/tree/linux/a30-bringup/linux/live)
