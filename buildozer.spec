# ============================================================
# buildozer.spec 下書き — FRLG ID Converter (個人用・debugビルド)
# リポジトリのルート (main.py と同じ場所) に置く
# ============================================================
[app]

# アプリ表示名
title = FRLG ID Converter

# パッケージ名 (半角英小文字・数字・ドット)
# ※一度インストールして使い始めたら変えないこと。
#   変えると「別のアプリ」として扱われます
package.name = frlgconverter

# パッケージドメイン (逆ドメイン形式の目安でOK、個人用なら仮で可)
package.domain = org.shota

# ソースの場所 (このファイルと同じフォルダ)
source.dir = .

# ソースに含める拡張子 (csvはポケモン名データ用)
source.include_exts = py,png,jpg,kv,atlas,csv

# バージョン (更新のたびに上げる: 0.1 → 0.2 ...)
version = 0.1

# 必要なライブラリ: Kivyだけ。変換ロジックは標準ライブラリのみで動く
requirements = python3,kivy

# 画面の向き: 縦固定
orientation = portrait

# フルスクリーンにしない
fullscreen = 0

# Androidパーミッション:
# 2026-12-03修正: 同梱CSVは未保存のため、初回だけ PokeAPI の
# CSV をダウンロードする方式にした (v4 と同じ)。そのため
# INTERNET が要る。CSV を同梱できた時点で外してよい。
android.permissions = INTERNET

[buildozer]

# ログの詳しさ (2が最大。失敗した時に原因が見やすい)
log_level = 2

# root実行の警告 (GitHub Actions上では1のままでOK)
warn_on_root = 1
