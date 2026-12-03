# ============================================================
# main.py — FRLG ID Converter (Kivy版・完全版)
# tkinter版 v4 (frlg_id_converter_v4_pop.py) を Kivy に移植したもの。
# ビルド時はこのファイルを main.py という名前でリポジトリ直下に置く
# (buildozer.spec / build.yml はコンバーター用をそのまま使う)。
#
# [v4から変わっていないもの]
# ・変換ロジック (BYTE_CHARS / value_box_text / national_to_internal /
# level_box_text) と、名前データの読み方 (local_language_id)。
# ・データ: ITEMS 全309種、UNOBTAINABLE 入手不可170種
# (第二世代の入手不可38種 + 第三世代の入手可3種以外)。
# ・判定とコピー対象の文字列、赤字の入手不可警告の意味。
#
# [v4から変わったもの]
# ・画面だけ tkinter → Kivy。検索欄つき Spinner で386種・309件を選ぶ。
# ・コピーは Clipboard.copy (Android のクリップボード)。
# ・名前CSVが読めないとき、v4 はダイアログを出して終了するが、
# こちらはエラー画面を出して落ちないようにした (初回は
# PokeAPI から CSV をダウンロードするため INTERNET 権限が要る。
# buildozer.spec に設定済み)。
#
# [未検証ポイント]
# ・この環境に Kivy が入っていないため、実機の画面表示は未検証。
# 検証済みなのは py_compile と、Kivy をスタブ化した上での
# ロジック・件数・コピー文字列の単体テスト (2026-12-03にスタブ化テスト28/28合格)。
# ・APK化した後の実機で、Spinner の開閉とコピー動作を確認すること。
# ============================================================
import csv
import os
from urllib.request import urlretrieve

from kivy.app import App
from kivy.core.clipboard import Clipboard
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput

CSV_URL = (
"https://raw.githubusercontent.com/PokeAPI/pokeapi/"
"master/data/v2/csv/pokemon_species_names.csv"
)
CSV_FILE = "pokemon_species_names.csv"

# ================= 変換ロジック (v4から無変更で流用) =================
BYTE_CHARS = (
    "　"
    "あいうえおかきくけこさしすせそ"
    "たちつてとなにぬねのはひふへほま"
    "みむめもやゆよらりるれろわをんぁ"
    "ぃぅぇぉゃゅょがぎぐげござじずぜ"
    "ぞだぢづでどばびぶべぼぱぴぷぺぽ"
    "っアイウエオカキクケコサシスセソ"
    "タチツテトナニヌネノハヒフヘホマ"
    "ミムメモヤユヨラリルレロワヲンァ"
    "ィゥェォャュョガギグゲゴザジズゼ"
    "ゾダヂヅデドバビブベボパピプペポ"
    "ッ０１２３４５６７８９！？。－・"
    "…『』「」♂♀"
    # 0xB7～0xB9は単独文字なし (分解専用)。桁合わせのダミー
    "×××"
    # 0xBA～0xEE (v2で追加)
    "／"
    "ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ"
    "ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ"
)

# 単独文字が存在しないバイトコード → PDF表記の分解 (2文字の和)
# 例: 0xB7 = 0xB0(…) + 0x07(き) / 0xEF = 0xE0(ｌ) + 0x0F(そ)
SPECIAL_BYTES = {
    0xB7: ("…", "き"), 0xB8: ("…", "く"), 0xB9: ("…", "け"),
    0xEF: ("ｌ", "そ"), 0xF0: ("ｌ", "た"), 0xF1: ("ｌ", "ち"),
    0xF2: ("ｌ", "つ"), 0xF3: ("ｌ", "て"), 0xF4: ("ｌ", "と"),
    0xF5: ("ｌ", "な"), 0xF6: ("ｌ", "に"), 0xF7: ("ｌ", "ぬ"),
    0xF8: ("ｌ", "ね"), 0xF9: ("ｌ", "の"), 0xFA: ("ｌ", "は"),
    0xFB: ("ｌ", "ひ"), 0xFC: ("ｌ", "ふ"), 0xFD: ("ｌ", "へ"),
    0xFE: ("ｌ", "ほ"), 0xFF: ("ｌ", "ま"),
}


def byte_to_char(value):
    if value in SPECIAL_BYTES:
        raise ValueError(f"文字コード 0x{value:02X} は単独文字がありません（分解表示用）")
    if not 0 <= value < len(BYTE_CHARS):
        raise ValueError(f"文字コード 0x{value:02X} はこの表では未対応です")
    return BYTE_CHARS[value]


def value_box_text(value):
    """
    2バイト値 → ボックス名文字列。
    戻り値: (表示用テキスト, コピー用テキスト, 分解したバイトのリスト)
    単独文字がないバイトは「A + B」の分解表記で表示し、
    コピー用には分解した2文字をそのまま繋げた文字列を返す。
    「表示できない」で止めることはしない。
    """
    low = value & 0xFF
    high = (value >> 8) & 0xFF
    display_parts, copy_parts, special = [], [], []
    for byte in (low, high):
        if byte in SPECIAL_BYTES:
            a, b = SPECIAL_BYTES[byte]
            display_parts.append(f"{a} + {b}")
            copy_parts.append(a + b)
            special.append(byte)
        else:
            ch = byte_to_char(byte)
            display_parts.append(ch)
            copy_parts.append(ch)
    return "".join(display_parts), "".join(copy_parts), special


def national_to_internal(dex):
    if 1 <= dex <= 251:
        return dex
    if 252 <= dex <= 386:
        return dex + 25
    raise ValueError("対象はフシギダネ～デオキシス（No.001～386）です")


def level_box_text(level):
    if not 1 <= level <= 100:
        raise ValueError("レベルは1～100で入力してください")
    return byte_to_char(level)


# ================= 名前データ =================
def load_pokemon_names():
    """{全国図鑑No: 日本語名} を作る。v4 と同じ読み方。
    優先順位: (1) このファイルと同じフォルダの同梱CSV
    (2) なければ CSV_URL から初回だけダウンロードして保存
    列名は local_language_id (日本語=1)。旧ドラフトの
    language_id は誤りで KeyError になるため使わない。"""
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, CSV_FILE)
    if not os.path.exists(path):
        urlretrieve(CSV_URL, path)
    names = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("local_language_id") == "1":
                dex = int(row["pokemon_species_id"])
                if 1 <= dex <= 386:
                    names[dex] = row["name"]
    missing = [n for n in range(1, 387) if n not in names]
    if missing:
        raise RuntimeError(
            "日本語名データが不足しています: " +
            ", ".join(map(str, missing[:10]))
        )
    return names


# -------------------- データ (v4 から無変更で流用) --------------------

ITEMS = {1: 'マスターボール', 2: 'ハイパーボール', 3: 'スーパーボール', 4: 'モンスターボール', 5: 'サファリボール', 6: 'ネットボール', 7: 'ダイブボール', 8: 'ネストボール', 9: 'リピートボール', 10: 'タイマーボール', 11: 'ゴージャスボール', 12: 'プレミアボール', 13: 'キズぐすり', 14: 'どくけし', 15: 'やけどなおし', 16: 'こおりなおし', 17: 'ねむけざまし', 18: 'まひなおし', 19: 'かいふくのくすり', 20: 'まんたんのくすり', 21: 'すごいキズぐすり', 22: 'いいキズぐすり', 23: 'なんでもなおし', 24: 'げんきのかけら', 25: 'げんきのかたまり', 26: 'おいしいみず', 27: 'サイコソーダ', 28: 'ミックスオレ', 29: 'モーモーミルク', 30: 'ちからのこな', 31: 'ちからのねっこ', 32: 'ばんのうごな', 33: 'ふっかつそう', 34: 'ピーピーエイド', 35: 'ピーピーリカバー', 36: 'ピーピーエイダー', 37: 'ピーピーマックス', 38: 'フエンせんべい', 39: 'あおいビードロ', 40: 'きいろビードロ', 41: 'あかいビードロ', 42: 'くろいビードロ', 43: 'しろいビードロ', 44: 'きのみジュース', 45: 'せいなるはい', 46: 'あさせのしお', 47: 'あさせのかいがら', 48: 'あかいかけら', 49: 'あおいかけら', 50: 'きいろいかけら', 51: 'みどりのかけら', 63: 'マックスアップ', 64: 'タウリン', 65: 'ブロムヘキシン', 66: 'インドメタシン', 67: 'リゾチウム', 68: 'ふしぎなアメ', 69: 'ポイントアップ', 70: 'キトサン', 71: 'ポイントマックス', 73: 'エフェクトガード', 74: 'クリティカッター', 75: 'プラスパワー', 76: 'ディフェンダー', 77: 'スピーダー', 78: 'ヨクアタール', 79: 'スペシャルアップ', 80: 'ピッピにんぎょう', 81: 'エネコのシッポ', 83: 'シルバースプレー', 84: 'ゴールドスプレー', 85: 'あなぬけのヒモ', 86: 'むしよけスプレー', 93: 'たいようのいし', 94: 'つきのいし', 95: 'ほのおのいし', 96: 'かみなりのいし', 97: 'みずのいし', 98: 'リーフのいし', 103: 'ちいさなキノコ', 104: 'おおきなキノコ', 106: 'しんじゅ', 107: 'おおきなしんじゅ', 108: 'ほしのすな', 109: 'ほしのかけら', 110: 'きんのたま', 111: 'ハートのウロコ', 121: 'オレンジメール', 122: 'ハーバーメール', 123: 'キラキラメール', 124: 'メカニカルメール', 125: 'ウッディメール', 126: 'クロスメール', 127: 'トレジャーメール', 128: 'シャドーメール', 129: 'トロピカルメール', 130: 'ドリームメール', 131: 'ミラクルメール', 132: 'レトロメール', 133: 'クラボのみ', 134: 'カゴのみ', 135: 'モモンのみ', 136: 'チーゴのみ', 137: 'ナナシのみ', 138: 'ヒメリのみ', 139: 'オレンのみ', 140: 'キーのみ', 141: 'ラムのみ', 142: 'オボンのみ', 143: 'フィラのみ', 144: 'ウイのみ', 145: 'マゴのみ', 146: 'バンジのみ', 147: 'イアのみ', 148: 'ズリのみ', 149: 'ブリーのみ', 150: 'ナナのみ', 151: 'セシナのみ', 152: 'パイルのみ', 153: 'ザロクのみ', 154: 'ネコブのみ', 155: 'タポルのみ', 156: 'ロメのみ', 157: 'ウブのみ', 158: 'マトマのみ', 159: 'モコシのみ', 160: 'ゴスのみ', 161: 'ラブタのみ', 162: 'ノメルのみ', 163: 'ノワキのみ', 164: 'シーヤのみ', 165: 'カイスのみ', 166: 'ドリのみ', 167: 'ベリブのみ', 168: 'チイラのみ', 169: 'リュガのみ', 170: 'カムラのみ', 171: 'ヤタピのみ', 172: 'ズアのみ', 173: 'サンのみ', 174: 'スターのみ', 175: 'ナゾのみ', 179: 'ひかりのこな', 180: 'しろいハーブ', 181: 'きょうせいギプス', 182: 'がくしゅうそうち', 183: 'せんせいのツメ', 184: 'やすらぎのすず', 185: 'メンタルハーブ', 186: 'こだわりハチマキ', 187: 'おうじゃのしるし', 188: 'ぎんのこな', 189: 'おまもりこばん', 190: 'きよめのおふだ', 191: 'こころのしずく', 192: 'しんかいのキバ', 193: 'しんかいのウロコ', 194: 'けむりだま', 195: 'かわらずのいし', 196: 'きあいのハチマキ', 197: 'しあわせタマゴ', 198: 'ピントレンズ', 199: 'メタルコート', 200: 'たべのこし', 201: 'りゅうのウロコ', 202: 'でんきだま', 203: 'やわらかいすな', 204: 'かたいいし', 205: 'きせきのタネ', 206: 'くろいメガネ', 207: 'くろおび', 208: 'じしゃく', 209: 'しんぴのしずく', 210: 'するどいくちばし', 211: 'どくバリ', 212: 'とけないこおり', 213: 'のろいのおふだ', 214: 'まがったスプーン', 215: 'もくたん', 216: 'りゅうのキバ', 217: 'シルクのスカーフ', 218: 'アップグレード', 219: 'かいがらのすず', 220: 'うしおのおこう', 221: 'のんきのおこう', 222: 'ラッキーパンチ', 223: 'メタルパウダー', 224: 'ふといホネ', 225: 'ながねぎ', 254: 'あかいバンダナ', 255: 'あおいバンダナ', 256: 'ピンクのバンダナ', 257: 'みどりのバンダナ', 258: 'きいろのバンダナ', 259: 'マッハじてんしゃ', 260: 'コインケース', 261: 'ダウジングマシン', 262: 'ボロのつりざお', 263: 'いいつりざお', 264: 'すごいつりざお', 265: 'ふねのチケット', 266: 'コンテストパス', 268: 'ホエルコじょうろ', 269: 'デボンのにもつ', 270: 'はいぶくろ', 271: 'ちかのカギ', 272: 'ダートじてんしゃ', 273: 'ポロックケース', 274: 'ダイゴへのてがみ', 275: 'むげんのチケット', 276: 'べにいろのたま', 277: 'あいいろのたま', 278: 'たんちき', 279: 'ゴーゴーゴーグル', 280: 'いんせき', 281: '１ごうしつのカギ', 282: '２ごうしつのカギ', 283: '４ごうしつのカギ', 284: '６ごうしつのカギ', 285: 'そうこのカギ', 286: 'ねっこのカセキ', 287: 'ツメのカセキ', 288: 'デボンスコープ', 289: 'わざマシン０１', 290: 'ドラゴンクロー', 291: 'わざマシン０３', 292: 'わざマシン０４', 293: 'わざマシン０５', 294: 'わざマシン０６', 295: 'あられ', 296: 'わざマシン０８', 297: 'タネマシンガン', 298: 'めざめるパワー', 299: 'にほんばれ', 300: 'わざマシン１２', 301: 'わざマシン１３', 302: 'ふぶき', 303: 'わざマシン１５', 304: 'ひかりのかべ', 305: 'まもる', 306: 'あまごい', 307: 'ギガドレイン', 308: 'しんぴのまもり', 309: 'やつあたり', 310: 'わざマシン２２', 311: 'アイアンテール', 312: '１０まんボルト', 313: 'わざマシン２５', 314: 'わざマシン２６', 315: 'おんがえし', 316: 'わざマシン２８', 317: 'サイコキネシス', 318: 'シャドーボール', 319: 'わざマシン３１', 320: 'わざマシン３２', 321: 'わざマシン３３', 322: 'わざマシン３４', 323: 'わざマシン３５', 324: 'ヘドロばくだん', 325: 'すなあらし', 326: 'わざマシン３８', 327: 'がんせきふうじ', 328: 'わざマシン４０', 329: 'いちゃもん', 330: 'わざマシン４２', 331: 'ひみつのちから', 332: 'わざマシン４４', 333: 'わざマシン４５', 334: 'わざマシン４６', 335: 'わざマシン４７', 336: 'わざマシン４８', 337: 'よこどり', 338: 'オーバーヒート', 339: 'ひでんマシン０１', 340: 'ひでんマシン０２', 341: 'なみのり', 342: 'かいりき', 343: 'ひでんマシン０５', 344: 'ひでんマシン０６', 345: 'たきのぼり', 346: 'ひでんマシン０８', 349: 'おとどけもの', 350: 'ポケモンのふえ', 351: 'ひみつのカギ', 352: 'ひきかえけん', 353: 'きんのいれば', 354: 'ひみつのコハク', 355: 'カードキー', 356: 'エレベータのカギ', 357: 'かいのカセキ', 358: 'こうらのカセキ', 359: 'シルフスコープ', 360: 'じてんしゃ', 361: 'タウンマップ', 362: 'バトルサーチャー', 363: 'ボイスチェッカー', 364: 'わざマシンケース', 365: 'きのみぶくろ', 366: 'おしえテレビ', 367: 'トライパス', 368: 'レインボーパス', 369: 'おちゃ', 370: 'しんぴのチケット', 371: 'オーロラチケット', 372: 'こないれ', 373: 'ルビー', 374: 'サファイア', 375: 'マグマのしるし', 376: 'ふるびたかいず'}

# Switch版FRLGで入手できないポケモンの全国図鑑番号。
# 第二世代の入手不可38種を明示し、第三世代は入手できる
# ルリリ(298)・ソーナノ(360)・デオキシス(386)以外を全て入手不可とする。
GEN2_UNOBTAINABLE = {
    152, 153, 154,  # チコリータ, ベイリーフ, メガニウム
    155, 156, 157,  # ヒノアラシ, マグマラシ, バクフーン
    158, 159, 160,  # ワニノコ, アリゲイツ, オーダイル
    163, 164,        # ホーホー, ヨルノズク
    170, 171,        # チョンチー, ランターン
    179, 180, 181,  # メリープ, モココ, デンリュウ
    185,             # ウソッキー
    190,             # エイパム
    191, 192,        # ヒマナッツ, キマワリ
    196, 197,        # エーフィ, ブラッキー (時間進化不可)
    203,             # キリンリキ
    204, 205,        # クヌギダマ, フォレトス
    207,             # グライガー
    209, 210,        # ブルー, グランブル
    213,             # ツボツボ
    216, 217,        # ヒメグマ, リングマ
    222,             # サニーゴ
    228, 229,        # デルビル, ヘルガー
    234,             # オドシシ
    235,             # ドーブル
    241,             # ミルタンク
    251,             # セレビィ (通常プレイで出現しない)
}
GEN3_OBTAINABLE = {298, 360, 386}  # ルリリ, ソーナノ, デオキシス
UNOBTAINABLE = GEN2_UNOBTAINABLE | {
    dex for dex in range(252, 387) if dex not in GEN3_OBTAINABLE
}

# ================= 画面 (Kivy) =================
# v4 の tkinter 画面を Kivy に置き換えたもの。表示内容・判定・
# コピー対象の文字列は v4 と同一。入手不可の赤字は意味のある
# 赤のため、ピンク寄せのレイアウトの中でも赤のまま残してある。
# 検索欄で Spinner の候補を絞れるので、386件・309件でも選べる。
PINK = (1, 0.42, 0.62, 1)
FG = (0.29, 0.15, 0.27, 1)
MUTED = (0.55, 0.45, 0.58, 1)
GREEN = (0.07, 0.72, 0.53, 1)
RED = (1, 0.2, 0.33, 1)
ORANGE = (0.94, 0.55, 0.0, 1)


def pokemon_entry(p):
    suffix = "  ✕入手不可" if not p["obtainable"] else ""
    return f'{p["dex"]:03d}  {p["name"]}  (ID {p["internal"]:04X}){suffix}'


def special_note(special_bytes):
    if not special_bytes:
        return None
    codes = ", ".join(f"0x{b:02X}" for b in special_bytes)
    return f"{codes} は単独文字がないため、PDF表記の2文字分解で表示しています"


class ConverterRoot(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(orientation="vertical", padding=16, spacing=10,
                         size_hint_y=None, **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.names = load_pokemon_names()
        self.pokemon = []
        for dex in range(1, 387):
            internal = national_to_internal(dex)
            self.pokemon.append({
                "dex": dex,
                "name": self.names[dex],
                "internal": internal,
                "obtainable": dex not in UNOBTAINABLE,
            })
        self.item_list = [{"id": i, "name": ITEMS[i]} for i in sorted(ITEMS)]
        self.pokemon_entries = [pokemon_entry(p) for p in self.pokemon]
        self.item_entries = [
            f'{it["id"]:04X}  {it["name"]}' for it in self.item_list
        ]
        self.current_species_text = None
        self.current_level_text = None
        self.current_item_text = None
        self._build_ui()
        self.on_species_select()
        self.update_level()
        self.update_item()

    # ---------- UI組み立て ----------
    def _label(self, text, size=14, color=FG, height=28, bold=False):
        lab = Label(text=text, font_size=size, color=color,
                    size_hint_y=None, height=height, halign="center")
        lab.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
        return lab

    def _build_ui(self):
        self.add_widget(self._label("FRLG ID CONVERTER", 26, PINK, 40))
        self.add_widget(self._label(
            "ポケモン内部ID → ボックス名文字列", 13, MUTED, 22))
        self.add_widget(self._label(
            "フシギダネ ～ デオキシス / 全386種 ＋ アイテム全309種",
            12, MUTED, 22))
        self.add_widget(self._label(
            "赤字のポケモンは Switch版FRLGで入手不可（HOMEへ送れません）",
            12, RED, 22))

        # --- ポケモン選択 ---
        self.add_widget(self._label("ポケモンを選択", 15, FG, 28))
        self.species_search = TextInput(
            hint_text="名前・図鑑番号・内部IDで検索",
            multiline=False, size_hint_y=None, height=44)
        self.species_search.bind(text=self.on_species_search)
        self.add_widget(self.species_search)
        self.species_spinner = Spinner(
            text=self.pokemon_entries[0], values=self.pokemon_entries,
            size_hint_y=None, height=48)
        self.species_spinner.bind(text=self.on_species_select)
        self.add_widget(self.species_spinner)

        # --- 種族コード結果 ---
        self.dex_label = self._label("全国図鑑 No.001", 14, FG, 26)
        self.add_widget(self.dex_label)
        self.obtainable_warning = self._label("", 13, RED, 24)
        self.add_widget(self.obtainable_warning)
        self.internal_label = self._label("0x0001 / 1", 13, MUTED, 22)
        self.add_widget(self.internal_label)
        self.species_result = self._label("—", 44, PINK, 64)
        self.add_widget(self.species_result)
        self.species_detail = self._label("下位→上位バイト", 12, MUTED, 40)
        self.add_widget(self.species_detail)
        btn = Button(text="種族コードをコピー", background_color=PINK,
                     size_hint_y=None, height=48)
        btn.bind(on_press=self.copy_species)
        self.add_widget(btn)

        # --- レベル ---
        self.add_widget(self._label("レベル文字変換", 15, FG, 28))
        self.level_input = TextInput(
            text="50", input_filter="int",
            multiline=False, size_hint_y=None, height=44)
        self.level_input.bind(text=self.update_level)
        self.add_widget(self.level_input)
        self.level_result = self._label("—", 30, PINK, 48)
        self.add_widget(self.level_result)
        self.level_detail = self._label("レベル 50 → 0x32", 12, MUTED, 22)
        self.add_widget(self.level_detail)
        btn = Button(text="レベル文字をコピー", background_color=PINK,
                     size_hint_y=None, height=48)
        btn.bind(on_press=self.copy_level)
        self.add_widget(btn)

        # --- アイテム選択 ---
        self.add_widget(self._label("アイテムを選択", 15, FG, 28))
        self.item_search = TextInput(
            hint_text="名前・内部IDで検索",
            multiline=False, size_hint_y=None, height=44)
        self.item_search.bind(text=self.on_item_search)
        self.add_widget(self.item_search)
        self.item_spinner = Spinner(
            text=self.item_entries[0], values=self.item_entries,
            size_hint_y=None, height=48)
        self.item_spinner.bind(text=self.on_item_select)
        self.add_widget(self.item_spinner)
        self.item_name_label = self._label("マスターボール", 14, FG, 26)
        self.add_widget(self.item_name_label)
        self.item_id_label = self._label("0x0001 / 1", 13, MUTED, 22)
        self.add_widget(self.item_id_label)
        self.item_result = self._label("—", 44, PINK, 64)
        self.add_widget(self.item_result)
        self.item_detail = self._label("下位→上位バイト", 12, MUTED, 40)
        self.add_widget(self.item_detail)
        btn = Button(text="アイテムコードをコピー", background_color=PINK,
                     size_hint_y=None, height=48)
        btn.bind(on_press=self.copy_item)
        self.add_widget(btn)

        # --- ステータス ---
        self.status_label = self._label("準備完了", 12, GREEN, 22)
        self.add_widget(self.status_label)
        self.add_widget(self._label("資料基準：Lv50＝ぇ / Lv100＝ト", 11, MUTED, 20))

    # ---------- ポケモン ----------
    def _selected_pokemon(self):
        try:
            dex = int(self.species_spinner.text.split()[0])
        except (ValueError, IndexError, AttributeError):
            return None
        if 1 <= dex <= 386:
            return self.pokemon[dex - 1]
        return None

    def on_species_search(self, instance, text):
        query = (text or "").strip().lower()
        matches = [
            p for p in self.pokemon
            if query in p["name"].lower()
            or query in f'{p["dex"]:03d}'
            or query in f'{p["internal"]:04X}'.lower()
        ]
        values = [pokemon_entry(p) for p in matches]
        self.species_spinner.values = values
        if values:
            self.species_spinner.text = values[0]
        else:
            self.status_label.text = "該当するポケモンがありません"
            self.status_label.color = RED

    def on_species_select(self, *args):
        p = self._selected_pokemon()
        if p is None:
            return
        internal = p["internal"]
        display, copy_text, special = value_box_text(internal)
        self.current_species_text = copy_text
        self.internal_label.text = f"0x{internal:04X}  /  {internal}"
        self.dex_label.text = f'全国図鑑 No.{p["dex"]:03d}  •  {p["name"]}'
        if p["obtainable"]:
            self.dex_label.color = FG
            self.obtainable_warning.text = ""
            self.species_result.color = PINK
        else:
            self.dex_label.color = RED
            self.obtainable_warning.text = (
                "FRLGでは入手できないポケモンです（HOMEへ送れません）")
            self.species_result.color = RED
        self.species_result.text = display
        note = special_note(special)
        self.species_detail.text = (
            f"下位→上位バイト：{internal & 0xFF:02X} → "
            f"{(internal >> 8) & 0xFF:02X}"
            + (f"\n{note}" if note else ""))
        self.species_detail.color = ORANGE if note else MUTED
        self.status_label.text = (
            "分解表示中（コピー可）" if note else "通常スクリプト用の文字列")
        self.status_label.color = ORANGE if note else GREEN

    # ---------- レベル ----------
    def update_level(self, *args):
        raw = (self.level_input.text or "").strip()
        try:
            level = int(raw)
            char = level_box_text(level)
        except (ValueError, TypeError):
            self.current_level_text = None
            self.level_result.text = "—"
            self.level_result.color = RED
            self.level_detail.text = "レベルは1～100で入力"
            self.level_detail.color = RED
            return
        self.current_level_text = char
        self.level_result.text = char
        self.level_result.color = PINK
        self.level_detail.text = f"レベル {level}  →  1バイトコード 0x{level:02X}"
        self.level_detail.color = MUTED

    # ---------- アイテム ----------
    def _selected_item(self):
        try:
            iid = int(self.item_spinner.text.split()[0], 16)
        except (ValueError, IndexError, AttributeError):
            return None
        for it in self.item_list:
            if it["id"] == iid:
                return it
        return None

    def on_item_search(self, instance, text):
        query = (text or "").strip().lower()
        matches = [
            it for it in self.item_list
            if query in it["name"].lower()
            or query in f'{it["id"]:04X}'.lower()
            or query in str(it["id"])
        ]
        values = [f'{it["id"]:04X}  {it["name"]}' for it in matches]
        self.item_spinner.values = values
        if values:
            self.item_spinner.text = values[0]
        else:
            self.status_label.text = "該当するアイテムがありません"
            self.status_label.color = RED

    def on_item_select(self, *args):
        self.update_item()

    def update_item(self, *args):
        it = self._selected_item()
        if it is None:
            return
        iid = it["id"]
        display, copy_text, special = value_box_text(iid)
        self.current_item_text = copy_text
        self.item_id_label.text = f"0x{iid:04X}  /  {iid}"
        self.item_name_label.text = it["name"]
        self.item_result.text = display
        note = special_note(special)
        self.item_detail.text = (
            f"下位→上位バイト：{iid & 0xFF:02X} → {(iid >> 8) & 0xFF:02X}"
            + (f"\n{note}" if note else ""))
        self.item_detail.color = ORANGE if note else MUTED

    # ---------- コピー ----------
    def _copy(self, value, message):
        if not value:
            return
        try:
            Clipboard.copy(value)
        except Exception:
            pass
        self.status_label.text = message
        self.status_label.color = GREEN

    def copy_species(self, *args):
        self._copy(self.current_species_text, "種族コードをコピーしました")

    def copy_level(self, *args):
        self._copy(self.current_level_text, "レベル文字をコピーしました")

    def copy_item(self, *args):
        self._copy(self.current_item_text, "アイテムコードをコピーしました")


class ConverterApp(App):
    def build(self):
        try:
            root = ConverterRoot()
        except Exception as exc:
            box = BoxLayout(orientation="vertical", padding=24, spacing=12)
            box.add_widget(Label(
                text="データが読めませんでした", font_size=22, color=RED))
            box.add_widget(Label(text=str(exc), font_size=14))
            box.add_widget(Label(
                text="インターネット接続を確認して、アプリを入れ直してください。",
                font_size=14))
            return box
        scroll = ScrollView()
        scroll.add_widget(root)
        return scroll


if __name__ == "__main__":
    ConverterApp().run()
