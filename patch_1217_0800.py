# -*- coding: utf-8 -*-
"""12/17 08:00回: pokeso 12/17 08:00時点の最高買取を再確認（30th 18,700／FUTURISTIC 44,500／
テラスタル16,200／インフェルノX 15,800／ブラックボルト20,200／151 42,000／デッキ11,500＝いずれも12/16 16:00と同額）。
12/16 23:45〜23:59締切の4件（POTATO KING・ガンギ・ドラゴンスター通販・イオン）を受付終了として注記。
DMMマイカ30thは12/17 08:19時点もメンテナンス継続。
"""
import json, re

VERIFIED = {
    'rakuten-30th-dec2026', 'luruna-30th-2', 'cherumo-30th-set', 'other-20261212-tcgsuch-30th',
    'other-20261207-dandan-30th', 'other-20261208-shimamura-30th', 'other-20261212-potatoking-30th',
    'amazon-30th-invite', 'other-20261208-amiami-30th', 'pokecen-30th-dec', 'other-20261214-aeon-30th',
    'other-20261215-dorasuta-30th', 'fukufuku-30th', 'other-20261216-prism-30th',
    'other-20261211-gangi-terrastal', 'other-20261211-dandan-151', 'other-20261211-dandan-vstar',
    'other-20261209-fukufuku-blackbolt', 'other-20261209-luruna-infernox', 'luruna-pd30-2',
    'other-20261207-dandan-futuristic', 'other-20261216-dandan-futuristic2',
    'other-20261212-futaba-terafukuoka-30th', 'other-20261214-morimachi-30th',
    'other-20261215-beppu-30th', 'other-20261215-nakatsu-30th', 'other-20261215-hbst-kokura-30th',
}

CLOSED = {
    'other-20261212-potatoking-30th': '12/16 23:45',
    'other-20261211-gangi-terrastal': '12/16 23:59',
    'other-20261215-dorasuta-30th': '12/16 23:59',
    'other-20261214-aeon-30th': '12/16 23:59',
}

TODAY_NOTE = '（12/17 08:00 pokesoの最高買取も同額を再確認）'


def upd(it):
    i = it.get('id')
    m = it.get('market')
    if m and isinstance(m.get('note'), str):
        if i in VERIFIED and '12/17 08:00' not in m['note']:
            m['note'] = m['note'].replace('12/16 16:00 pokeso', '12/17 08:00 pokeso')
            if '12/17 08:00' not in m['note']:
                m['note'] = m['note'] + TODAY_NOTE
    if i in CLOSED:
        p = it.get('period') or ''
        if '受付終了' not in p:
            it['period'] = p + f"（{CLOSED[i]}で受付終了）"
        n = it.get('note') or ''
        if '受付終了' not in n:
            it['note'] = n + f"／※{CLOSED[i]}の締切をもって受付終了（12/17 08:00時点）。"
    if i == 'dmm-30th-dec2026':
        n = it.get('note') or ''
        if '12/17 08:19' not in n:
            it['note'] = n + ("／※12/17 08:19時点もキャンペーンURLは「ただいまメンテナンス中です」のまま"
                              "（公式Xに新告知なし・新締切/当選発表日は未発表）。")
    if i in ('other-20261211-edion-set1', 'other-20261211-edion-set2'):
        n = it.get('note') or ''
        if '12/17 08:00' not in n:
            it['note'] = n + ("／※12/17 08:00 pokesoの最高買取では構成商品のシュリンク付きが上昇"
                              "（ホワイトフレア16,500→20,500・ストームエメラルダ6,000→6,600・アビスアイ6,500→7,600・"
                              "ニンジャスピナー6,000→7,400・メガブレイブ7,400→8,600・メガシンフォニア6,100→7,700）。"
                              "セット判定に使う「シュリンクなし」値は未再取得のため手取りは12/16 16:00値を据え置き。")
    return it


path = 'data_other.json'
data = json.load(open(path, encoding='utf-8'))
for it in data:
    upd(it)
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
    j = json.dumps(arr, ensure_ascii=False)
    if newjson is None:
        newjson = j
    else:
        assert j == newjson, 'ITEMS blocks differ'
for s, e, _ in sorted(spans, key=lambda t: -t[0]):
    h = h[:s] + newjson + h[e:]

h = h.replace("DATA_AT = new Date('2026-12-16T16:00:00+09:00')", "DATA_AT = new Date('2026-12-17T08:00:00+09:00')")
h = h.replace('情報は2026-12-16 16:00時点', '情報は2026-12-17 08:00時点')
h = h.replace('<p>データ基準：<b>2026年12月16日（水）16:00 JST</b>。', '<p>データ基準：<b>2026年12月17日（木）08:00 JST</b>。')
h = h.replace('既存案件は12/16 16:00時点', '既存案件は12/17 08:00時点')

NEWK = ('<p><span class="k">基準割れ（2026/12/17 08:00時点の受付中）</span>：30thプレミアムデッキ（Luruna 12/25・ポケセン当落済み）実質+3,840円'
        '（中央値なら+1,590円。買取11,500／別集計では買取コレクト12,100で+4,440円）／'
        'TSUTAYA別府上人ヶ浜店のMEGAドリームex単体（シュリンクなし9,900〜10,500円で差額4,400〜5,000円−往復交通費420円）／'
        'ジョーシン MEGAドリームex（1/20締切・5,500円＋送料無料→買取11,000円）は買取発送800円を引くと+4,700円／'
        'ハドウシーカー Amazon招待 −800〜−100円／POTATO KING ハドウシーカー −880円・ニンジャスピナー +20円。<br>'
        '30th BOXは<b>18,700円</b>（買取コレクターズ・29店／中央値17,500円、シュリンクなし<b>15,000円</b>＝トレカZ）で'
        '12/16 16:00から横ばい（30日前22,000円→−15%）。FUTURISTIC BOXは<b>44,500円</b>（LHUB）で据え置き'
        '（定価27,500円で差額+17,000円→購入履歴3,000円差引後+12,400円）。テラスタルフェスex <b>16,200円</b>／'
        'インフェルノX <b>15,800円</b>／ブラックボルト 20,200／151 42,000／VSTAR 25,900／プレミアムデッキ 11,500はいずれも据え置き。'
        'エディオン福袋は構成商品のシュリンク付き最高値が上昇（ホワイトフレア20,500・メガブレイブ8,600等）したが、'
        'セット判定のシュリンクなし値は未再取得のため前回値（セット①+20,200／②+25,400）を据え置き。'
        'PS5 Pro 253,000／Switch2多言語 82,300／GR IV HDF 256,600／山崎18年（箱有88,000・箱無79,000）は12/17 08:00に未再取得（12/16 16:00値）。<br>'
        '<span class="k">締切済み</span>：<b>12/16夜</b> POTATO KING 30th（23:45）／ガンギ テラスタル／ドラゴンスター通販30th／イオン30th（イオンカード限定）／'
        'フタバ図書TERA粕屋町30th（12/15 21:00・基準割れのまま終了）／楽天ブックス30th（12/14 09:59）／TCG SUCH 30th（12/14 23:00）／'
        'イトーヨーカドー洋酒抽選（12/13 11:59・当落12/18）／ノジマ福袋No.3 PS5 Pro（12/13 23:59）／トレカショップDANDAN 30th（12/13 23:59）。<br>'
        '<b>本日12/17</b>：<b>23:59 ホビーステーション小倉店/福岡天神店の30th</b>（2BOX当選で+13,000・シュリンク外し・マイナンバーカード必須）／'
        '15:00 ポケモンセンターオンライン FUTURISTIC BOXの当選発表（注文12/22 16:59まで）／0:00 トレカショップDANDANのFUTURISTIC再抽選が受付開始（12/21 23:59）。'
        '<b>どれも応募は無料</b>で、買うのは当選後だけです。</p>')
h2, n = re.subn(r'<p><span class="k">基準割れ（2026/12/16 16:00時点の受付中）</span>.*?</p>', NEWK, h, flags=re.S)
assert n == 2, n
h = h2
open('index.html', 'w', encoding='utf-8').write(h)
print('index items:', len(spans[0][2]))
