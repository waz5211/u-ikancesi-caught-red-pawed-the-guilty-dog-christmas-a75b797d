# u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d
[![make.fun · u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d.svg)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![rank](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/rank.svg?repo=waz5211/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)
[![reward](https://make.fun/badge/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d/reward.svg?repo=waz5211/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)](https://make.fun/bounty/u-ikancesi-caught-red-pawed-the-guilty-dog-christmas-a75b797d)

**It Was The Cat.** — a dog caught red-pawed beside the ruined Christmas
dinner: paws up in surrender, gravy and cranberry all over his muzzle, huge
innocent eyes looking anywhere but at the picked-clean turkey, the flipped
table, and the gravy paw prints leading straight to him. The cat, smug and
spotless, watches from behind the tree.

The picture is drawn entirely by code: `main.py` is pure Python standard
library (no PIL), rendering a supersampled cartoon scene into a pixel buffer
and writing a 1024×1024 PNG via `zlib`/`struct`.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png` (falling back to `./entry.png` if `/output` is not
writable).
