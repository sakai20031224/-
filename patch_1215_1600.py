# -*- coding: utf-8 -*-
"""12/15 16:00回: 相場を12/15 16:00値へ更新し、ホビーステーション（小倉店・福岡天神店）の30th再販抽選を追加。"""
import json, re, copy

M30 = ("12/15 16:00 pokeso（シュリンク付き・31店）：最高18,700円（トレカラウンジ・買取コレクターズ）／"
       "買取エノキング・買取オク18,600円／買取ギルド・TOP OFFER・ホムラ・トレカマサイ・トレカZ・当番18,500円／"
       "買取北斎・マッチョ・シンソク18,300円／トレカショップKURO 18,200円／中央値18,000円、価格帯14,500〜18,700円"
       "（12/15 08:00の19,000から−300。30日前22,500円→−16.9%）。"
       "シュリンクなしは最高15,000円（トレカZ通販専門・買取マッチョ・買取一丁目）／買取オク・TOP OFFER・ラントゥ14,500円／"
       "エノキング・ギルド・ホムラ・北斎13,000円／ペリペリなしは最高14,000円（トレカマサイ・マッチョ）。")
MBOLT = ("12/15 16:00 pokeso（シュリンク付き・25店）：最高20,200円（携帯空間）／買取ミライ20,000円／"
         "トレカショップKURO 19,500円／買取コレクターズ・トレカラウンジ19,300円／買取ミナト・エノキング19,100円／"
         "中央値18,950円（12/15 08:00の20,500から−300。30日前23,000円→−12.2%）。"
         "シュリンクなしは最高17,500円（買取EXPO）／買取北斎17,300円／買取エノキング・マッチョ・ホムラ17,000円。")
M151 = ("12/15 16:00 pokeso（シュリンク付き・28店）：最高42,000円（携帯空間・TOP OFFER・ラントゥ・据え置き）／"
        "森森買取41,800円／トレカマサイ41,500円／モバイル一番40,500円／中央値39,200円"
        "（12/15 08:00と同値。30日前45,200円→−7.1%）。シュリンクなしは最高39,000円（トレカマサイ）。")
MVSTAR = ("12/15 16:00 pokeso（シュリンク付き・25店）：最高25,900円（トレカマサイ・据え置き）／"
          "買取ギルド・ホムラ・トレカショップKURO 25,300円／買取コレクターズ25,100円／中央値24,500円（横ばい）。"
          "買取ホムラ（12/15 12:03・前日比−400）でもシュリンク有25,300円で裏取り。")
MTERA = ("12/15 16:00 pokeso（シュリンク付き・28店）：最高15,800円（トレカラウンジ・買取コレクターズ）／"
         "携帯空間・エノキング15,500円／トレカマサイ15,300円／ホムラ・シンソク・ギルド・オク15,100円／"
         "中央値14,950円（12/15 08:00の15,500から+300。30日前18,000円→−12.2%）。"
         "シュリンクなしは最高14,200円（買取EXPO）／エノキング・ホムラ14,100円。")
MINF = ("12/15 16:00 pokeso（シュリンク付き・29店）：最高15,300円（トレカマサイ）／買取当番・ホムラ・エノキング15,000円／"
        "シンソク14,800円／トレカラウンジ・コレクターズ14,700円／中央値14,700円"
        "（12/15 08:00の15,000から+300）。シュリンクなしは最高13,500円（トレカマサイ）。")
MPS5 = ("12/15 16:00 pokeso（新品未開封・27店）：CFI-7100B01 最高252,400円（22/27店が値上げ）／"
        "12/15 08:00の251,100円から+1,300。受付中の抽選は0件（入荷Now 12/15・ソニーストア次回未発表）。")
MSW = ("12/15 08:00 pokeso（新品未開封・28店）：最高82,000円（ドラゴンモバイル・買取ポケット）／"
       "TOP OFFER 81,800円／中央値81,000円（横ばい。16:00回は再取得せず据え置き）。"
       "Nintendo Storeは通常販売（69,980円・送料無料）で手取り+10,220円。")
MYAMA = ("12/15 16:00時点の大黒屋（12/15更新）：完品（箱有・ホロ有・QR有）88,000円／箱無79,000円で据え置き。"
         "ホロ有・QRシール無は箱有82,000円、ホロ無は箱有80,000円。買取商店92,000円（12/3更新のまま）。")
MDPD = ("12/15 16:00 pokeso（未開封・14店）：最高11,500円（買取ギルド・コレクターズ・当番・ホムラ・エノキング）／"
        "TOP OFFER 11,000円／中央値9,800円（12/15 08:00の12,200から−700）。"
        "定価6,200＋送料660＋買取発送800で最高値でも実質+3,840円＝5,000円基準割れ（中央値なら+2,140円）。")
MEDION1 = ("12/15 16:00 pokesoの「シュリンクなし」値で合計：30th 15,000（トレカZ・マッチョ・一丁目）＋"
           "ストームエメラルダ 6,200＋アビスアイ 6,400＋ニンジャスピナー 6,400＋メガブレイブ 7,300＋"
           "ブラックボルト 17,500（買取EXPO）＝58,800円。1店にまとめ売りすると下がるため下限は55,000円で計算。")
MEDION2 = ("12/15 16:00 pokesoの「シュリンクなし」値で合計：30th 15,000＋ストーム 6,200＋アビスアイ 6,400＋"
           "インフェルノX 13,500（トレカマサイ）＋メガシンフォニア 6,400＋ホワイトフレア 17,000＝64,500円。"
           "下限は59,000円で計算。")

STORES_NEW = {
    "id": "hbst-kokura",
    "name": "ホビーステーション 小倉店（あるあるCity B1F）",
    "pref": "福岡",
    "area": "小倉",
    "addr": "福岡県北九州市小倉北区浅野2-14-5 あるあるCity B1F",
    "lat": 33.8875235,
    "lng": 130.8847897,
    "down": {"min": 190, "km": 128, "note": "国道10号（中津・椎田経由）概算"},
    "hw": {"min": 105, "km": 117.6, "toll": 7600, "note": "東九州道・九州道・北九州都市高速（往復ETC概算）"},
    "routeNote": ("Googleマップ車ルート 2026-12-15 16:30：高速利用117.6km・約105分（ETC往復約7,600円の概算）。"
                  "下道は中津まで55.8km・約80分＋中津→小倉（国道10号）約72km・約110分＝128km・約3時間10分。"
                  "（下道往復380分−高速往復210分）×時給1,125円＋燃料差＝約2,650円 < 往復ETC7,600円なので下道を採用。"),
}

HBST = {
    "id": "other-20261215-hbst-kokura-30th",
    "storeIds": ["hbst-kokura"],
    "kind": "store",
    "cat": "poke",
    "ptype": "pokebox",
    "pref": "福岡",
    "area": "小倉",
    "title": "30th CELEBRATION 1BOX（ホビーステーション小倉店・全国28店舗の再販抽選／シュリンク外し・2BOXまで購入可）",
    "msrp": 7200,
    "price": ("7,200円（税込1BOX20パック・当選者は2BOXまで購入可＝2BOXで14,400円）／"
              "応募は0円（LivePocket）"),
    "market": {"low": 15000, "high": 15000, "kind": "actual",
               "note": ("この店は「シュリンクを外してお渡し」なのでシュリンクなし買取で判定。12/15 16:00 pokeso："
                        "シュリンクなし最高15,000円（トレカZ通販専門・買取マッチョ・買取一丁目）／"
                        "買取オク・TOP OFFER・ラントゥ14,500円（シュリンク付きなら最高18,700円）。"
                        "2BOX購入なら買取合計30,000円。")},
    "period": "12/15 12:00 〜 12/17 23:59",
    "deadline": "2026-12-17T23:59:00+09:00",
    "announce": "12/24（木）当選発表／購入期間 12/28（月）〜2027/1/7（木）",
    "buy": ("当選後、マイページの2次元バーコードとマイナンバーカードを持参して"
            "応募した店舗（小倉店 or 福岡天神店）で購入。2BOXまで購入可"),
    "method": ("LivePocketの抽選ページから「関東」または「関東以外」の枠を選び、"
               "1人1店舗だけ応募（小倉店は「関東以外」）"),
    "cond": ("LivePocket会員（無料）／1人1店舗のみ・複数店舗の応募はすべて無効／"
             "本人確認はマイナンバーカードのみ（氏名がLivePocketの登録と一致しないと購入不可）／"
             "商品はシュリンクを外してお渡し／購入は応募した店舗のみ・郵送不可／当選権の譲渡・代理購入不可"),
    "needsMember": True,
    "memberNote": ("【購入履歴は不要】LivePocketアカウント（無料）＋マイナンバーカード（このカード以外の身分証は不可）"),
    "url": "https://livepocket.jp/e/4b2ri",
    "urlLabel": "🎟️ 抽選ページ（LivePocket）",
    "xUrl": "https://www.hbst.net/",
    "xLabel": "🏬 ホビーステーション店舗一覧",
    "note": ("九州で応募できるのは小倉店と福岡天神店の2店（1人1店舗のみ）。小倉店は杵築から下道128km・約3時間10分、"
             "往復約6時間20分・燃料2,560円。2BOX購入できるので 30,000−14,400−2,600＝実質+13,000円"
             "（1BOXだけなら15,000−7,200−2,600＝+5,200円）。福岡天神店は161.4km・高速150分で下道は往復9時間超のため小倉店が有利。"
             "シュリンク外し渡し・マイナンバーカード必須・購入は12/28〜1/7の年末年始である点に注意。応募は無料。"),
    "foundAt": "2026-12-15T16:00:00+09:00",
    "netProfit": 13000,
    "pickup": "store",
}

M30IDS = ('rakuten-30th-dec2026', 'luruna-30th-2', 'cherumo-30th-set', 'dmm-30th-dec2026',
          'other-20261212-tcgsuch-30th', 'other-20261207-dandan-30th', 'other-20261208-shimamura-30th',
          'other-20261212-potatoking-30th', 'amazon-30th-invite', 'other-20261208-amiami-30th',
          'pokecen-30th-dec', 'other-20261214-aeon-30th', 'other-20261215-dorasuta-30th', 'fukufuku-30th')


def upd(it):
    i = it.get('id')
    if i in M30IDS and 'market' in it:
        it['market']['note'] = M30
        if it['market'].get('high') is not None:
            it['market']['high'] = 18700
        if it['market'].get('low') is not None:
            it['market']['low'] = 18000
        if isinstance(it.get('netProfit'), (int, float)):
            it['netProfit'] = it['netProfit'] - 300
    if i == 'cherumo-30th-set':
        it['market']['high'] = 30200
        it['netProfit'] = 15000
        it['market']['note'] = ("12/15 16:00 pokeso：30th BOX 最高18,700円（トレカラウンジ・買取コレクターズ・シュリンク付き31店）＋"
                                "30th プレミアムデッキ 最高11,500円（買取ギルド・コレクターズ・当番・ホムラ・エノキング）＝30,200円"
                                "（12/15 08:00の31,200から−1,000）。BOXのシュリンクなし15,000円。")
    elif i == 'rakuten-30th-dec2026':
        it['period'] = "12/11 10:00 〜 12/14 09:59（受付終了）"
    elif i == 'other-20261209-fukufuku-blackbolt':
        it['market']['note'] = MBOLT
        it['market']['high'] = 20200
        it['market']['low'] = 15000
        if isinstance(it.get('netProfit'), (int, float)):
            it['netProfit'] = it['netProfit'] - 300
    elif i == 'other-20261209-luruna-infernox':
        it['market']['note'] = MINF
        it['market']['high'] = 15300
        if isinstance(it.get('netProfit'), (int, float)):
            it['netProfit'] = it['netProfit'] + 300
    elif i == 'nojima-fuku-ps5pro':
        it['market']['note'] = MPS5
        try:
            it['resaleCheck']['netProfit'] = it['resaleCheck']['netProfit'] + 1300
        except Exception:
            pass
    elif i == 'amazon-yamazaki18':
        it['market']['note'] = MYAMA
    elif i == 'aeon-yamazaki18':
        it['market']['note'] = MYAMA + "受付は12/9で終了（記録用）。"
    elif i == 'itoyokado-yamazaki18':
        it['market']['note'] = MYAMA + "※受付は12/13 11:59で終了（当落12/18）。"
    elif i == 'nintendo-switch2-ml':
        it['market']['note'] = MSW
    elif i == 'other-20261211-dandan-151':
        it['market']['note'] = M151
        it['market']['high'] = 42000
        it['market']['low'] = 22000
        it['netProfit'] = 34600
    elif i == 'other-20261211-dandan-vstar':
        it['market']['note'] = MVSTAR
        it['market']['high'] = 25900
        it['netProfit'] = 18800
    elif i == 'other-20261211-gangi-terrastal':
        it['market']['note'] = MTERA
        it['market']['high'] = 15800
        it['market']['low'] = 14500
        it['netProfit'] = 8800
    elif i == 'other-20261211-edion-set1':
        it['market']['note'] = MEDION1
        it['market']['high'] = 58800
        it['market']['low'] = 55000
        it['netProfit'] = 20600
    elif i == 'other-20261211-edion-set2':
        it['market']['note'] = MEDION2
        it['market']['high'] = 64500
        it['market']['low'] = 59000
        it['netProfit'] = 26300
    elif i == 'other-20261212-futaba-terafukuoka-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 15000
        it['market']['note'] = ("この店は「BOX商品はシュリンクを剥がしてお渡し」なのでシュリンクなし買取で判定。12/15 16:00 pokeso："
                                "シュリンクなし最高15,000円（トレカZ・マッチョ・一丁目）／買取オク・TOP OFFER 14,500円"
                                "（シュリンク付きなら最高18,700円）。")
        it['note'] = (it.get('note') or '') + ("／※12/15 16:00のシュリンクなし15,000円で再計算：差額+7,800円−往復交通費3,000円"
                                               "＝実質+4,800円で5,000円基準割れ（往復約8時間）。本日12/15 21:00締切。")
        it.pop('netProfit', None)
    elif i == 'other-20261214-morimachi-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 15000
        it['market']['note'] = ("この店は「シュリンクを切ってお渡し」なのでシュリンクなし買取で判定。12/15 16:00 pokeso："
                                "シュリンクなし最高15,000円（トレカZ・マッチョ・一丁目）／買取オク・TOP OFFER 14,500円"
                                "（シュリンク付きなら最高18,700円）。")
        it['note'] = (it.get('note') or '') + ("／※12/15 16:00のシュリンクなし15,000円で再計算：差額+7,800円−往復燃料900円"
                                               "＝実質+6,900円で5,000円基準は残る（買取発送800円込みなら+6,100円）。")
    elif i == 'other-20261215-beppu-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 15000
        it['market']['note'] = ("この店は「シュリンクはカットしてお渡し」なのでシュリンクなし買取で判定。12/15 16:00 pokeso："
                                "シュリンクなし最高15,000円（トレカZ・マッチョ・一丁目）／買取オク・TOP OFFER 14,500円"
                                "（シュリンク付きなら最高18,700円）。")
        it['note'] = (it.get('note') or '') + ("／※12/15 16:00のシュリンクなし15,000円で再計算：差額+7,800円−往復燃料420円"
                                               "＝実質+7,380円（買取発送800円込みなら+6,580円）で5,000円基準クリア。"
                                               "同時受付のMEGAドリームex（定価5,500円・買取11,000円）は単体+4,700円前後で基準割れのまま。")
    elif i == 'other-20261215-nakatsu-30th':
        it['market']['low'] = 15000
        it['market']['high'] = 18700
        it['market']['note'] = ("シュリンクの扱いが告知に記載されていないため両方で計算。シュリンク付きなら最高18,700円"
                                "（トレカラウンジ・買取コレクターズ）／シュリンクカットならシュリンクなし最高15,000円"
                                "（トレカZ・マッチョ・一丁目）。12/15 16:00 pokeso。")
        it['note'] = (it.get('note') or '') + ("／※12/15 16:00値で再計算：シュリンク付き18,700円なら差額+11,500−往復燃料1,100＝+10,400円、"
                                               "シュリンクカット15,000円なら+7,800−1,100＝+6,700円。どちらでも5,000円基準は残る。")
    elif i == 'luruna-pd30-2':
        it['market']['high'] = 11500
        it['market']['note'] = MDPD
        it['netProfit'] = 3840
    return it


path = 'data_other.json'
data = json.load(open(path, encoding='utf-8'))
for it in data:
    upd(it)
if not any(x.get('id') == HBST['id'] for x in data):
    data.append(copy.deepcopy(HBST))
json.dump(data, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('data_other:', len(data))

h = open('index.html', encoding='utf-8').read()
dec = json.JSONDecoder()

spans = []
for m in re.finditer(r'const ITEMS = ', h):
    obj, end = dec.raw_decode(h, m.end())
    spans.append((m.end(), end, obj))
assert len(spans) == 2, len(spans)
newjson = None
for s, e, arr in spans:
    for it in arr:
        upd(it)
    if not any(x.get('id') == HBST['id'] for x in arr):
        arr.append(copy.deepcopy(HBST))
    j = json.dumps(arr, ensure_ascii=False)
    if newjson is None:
        newjson = j
    else:
        assert j == newjson, 'ITEMS blocks differ'
for s, e, _ in sorted(spans, key=lambda t: -t[0]):
    h = h[:s] + newjson + h[e:]

sspans = []
for m in re.finditer(r'const STORES = ', h):
    obj, end = dec.raw_decode(h, m.end())
    sspans.append((m.end(), end, obj))
assert len(sspans) == 2, len(sspans)
sjson = None
for s, e, arr in sspans:
    if not any(x.get('id') == STORES_NEW['id'] for x in arr):
        arr.append(copy.deepcopy(STORES_NEW))
    j = json.dumps(arr, ensure_ascii=False)
    if sjson is None:
        sjson = j
    else:
        assert j == sjson, 'STORES blocks differ'
for s, e, _ in sorted(sspans, key=lambda t: -t[0]):
    h = h[:s] + sjson + h[e:]

h = h.replace("DATA_AT = new Date('2026-12-15T08:00:00+09:00')", "DATA_AT = new Date('2026-12-15T16:00:00+09:00')")
h = h.replace('情報は2026-12-15 08:00時点', '情報は2026-12-15 16:00時点')
h = h.replace('<p>データ基準：<b>2026年12月15日（火）08:00 JST</b>。', '<p>データ基準：<b>2026年12月15日（火）16:00 JST</b>。')
h = h.replace('既存案件は12/15 08:00時点', '既存案件は12/15 16:00時点')

NEWK = ('<p><span class="k">基準割れ（2026/12/15 16:00時点の受付中）</span>：30thプレミアムデッキ（Luruna・ポケセン）実質+3,840円（中央値なら+2,140円。買取12,200→11,500）／'
        'フタバ図書TERA粕屋町の30thはシュリンクなし15,000円に下がって実質+4,800円＝基準割れ（往復約8時間・本日21:00締切）／'
        'TSUTAYA別府上人ヶ浜店のMEGAドリームex単体（シュリンクなし9,900〜10,500円で差額4,400〜5,000円−往復交通費420円）／'
        'ジョーシン MEGAドリームex（1/20締切・5,500円＋送料無料→買取11,000円）は買取発送800円を引くと+4,700円／'
        'ハドウシーカー Amazon招待 −800〜−100円／POTATO KING ハドウシーカー −880円・ニンジャスピナー +20円。<br>'
        '30th BOXは12/15 16:00に18,700円へ−300（シュリンクなしは16,300→<b>15,000円</b>、30日前22,500円→−16.9%）。'
        'テラスタルフェスex 15,500→15,800（+300）／インフェルノX 15,000→15,300（+300）／ブラックボルト 20,500→20,200（−300）／PS5 Pro 252,400（+1,300）。<br>'
        '<span class="k">締切済み</span>：楽天ブックス30th（12/14 09:59）／TCG SUCH 30th（12/14 23:00）／'
        'イトーヨーカドー洋酒抽選（12/13 11:59・当落12/18）／TSUTAYA中津 ワンピST-37/38（12/13 23:59）／'
        'TSUTAYA積文館シュロアモール 30th（12/13 21:45）／しまむら30th（12/13 23:00）／福福トレカ ブラックボルト（12/13 23:59）／'
        'ノジマ福袋No.3 PS5 Pro（12/13 23:59・当選なら実質+11.2万円）／トレカショップDANDAN 30th（12/13 23:59）。'
        '<b>どれも応募は無料</b>で、買うのは当選後だけです。</p>')
h2, n = re.subn(r'<p><span class="k">基準割れ（2026/12/15 08:00時点の受付中）</span>.*?</p>', NEWK, h, flags=re.S)
assert n == 2, n
h = h2
open('index.html', 'w', encoding='utf-8').write(h)
print('index items:', len(spans[0][2]))
