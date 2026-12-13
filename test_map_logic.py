import json, sys, pathlib
import quickjs

HERE = pathlib.Path(__file__).resolve().parent
html = (HERE / 'index.html').read_text(encoding='utf-8')
page_js = html.split('<script>')[-1].split('</script>')[0]

ctx = quickjs.Context()
ctx.set_time_limit(30)
ctx.eval("""
var __els = {};
function __el(id){
  if(!__els[id]) __els[id] = {id:id, innerHTML:'', textContent:'', value:'', className:'', style:{},
    classList:{add:function(){},remove:function(){},toggle:function(){},contains:function(){return false}},
    addEventListener:function(){}, appendChild:function(){}, insertBefore:function(){},
    querySelector:function(){return __el('q')}, querySelectorAll:function(){return []},
    dataset:{}, setAttribute:function(){}, getAttribute:function(){return ''}, firstChild:null};
  return __els[id];
}
var document = {
  documentElement:{className:''},
  getElementById:function(id){ return __el(id); },
  querySelectorAll:function(){ return []; },
  querySelector:function(s){ return __el(s); },
  addEventListener:function(){},
  createElement:function(){ return __el('created'); }
};
var window = {location:{search:''}, scrollTo:function(){}, addEventListener:function(){}};
var localStorage = {getItem:function(){return null}, setItem:function(){}, removeItem:function(){}};
var navigator = {};
var LOG = [];
var console = { log: function(){ var a=[]; for(var i=0;i<arguments.length;i++){ var v=arguments[i]; a.push(typeof v==='string'?v:JSON.stringify(v)); } LOG.push(a.join(' ')); } };
var __pass = 0, __fail = 0;
function ok(name, cond, extra){ if(cond){ __pass++; console.log('  ok   ' + name); } else { __fail++; console.log('  FAIL ' + name + (extra===undefined?'':' -> ' + JSON.stringify(extra))); } }
function eq(name, a, b){ ok(name, JSON.stringify(a) === JSON.stringify(b), {got:a, want:b}); }
""")

# ページ本体の IIFE を実行し、検証用に内部関数を露出させる
inject = ("globalThis.__API = { ITEMS: ITEMS, netHand: netHand, shipInfo: shipInfo, shipFromPrice: shipFromPrice,\n"
          "  hurdleInfo: hurdleInfo, hurdleKey: hurdleKey, hurdleText: hurdleText, netHtml: netHtml,\n"
          "  meetsPremiumRule: meetsPremiumRule, sortItems: sortItems, state: state, cardHtml: cardHtml,\n"
          "  qualifiedNonTcg: qualifiedNonTcg,\n"
          "  mapSet: mapSet, onlineSet: onlineSet, kyushuSet: kyushuSet, currentMapItems: currentMapItems };\n")
idx = page_js.rstrip().rfind('})();')
js = page_js[:idx] + inject + page_js[idx:]
ctx.eval("var __SRC = %s;" % json.dumps(js))
try:
    ctx.eval("eval(__SRC); 'loaded'")
    print('  ok   ページのスクリプトがスタブDOM上で最後まで実行できる（renderAll/extLoad/jcLoad）')
except Exception as e:
    print('  FAIL ページのスクリプトが実行時に落ちる: %s' % e)
    sys.exit(1)

api = "globalThis.__API"


def run(src):
    return ctx.eval(src)


def rj(expr):
    return json.loads(ctx.eval("JSON.stringify(" + expr + ")"))


_pass = 0
_fail = 0


def ok(name, cond, extra=None):
    global _pass, _fail
    if cond:
        _pass += 1
        print('  ok   ' + name)
    else:
        _fail += 1
        print('  FAIL ' + name + ('' if extra is None else ' -> ' + json.dumps(extra, ensure_ascii=False)))


def eq(name, a, b):
    ok(name, a == b, {'got': a, 'want': b})


print('== 実質手取り（送料の読み取り） ==')
run("""
var t1 = __API.shipInfo({price:'6,000円＋送料680円', msrp:6000});
var t2 = __API.shipInfo({price:'7,200円（6,000円以上で送料無料）', msrp:7200});
var t3 = __API.shipInfo({price:'7,200円（税込・定価）＋送料680円＝7,880円', msrp:7880});
var t4 = __API.shipInfo({price:'1円（税込・ダメージ品）＋送料680円＝681円', msrp:681});
var t5 = __API.shipInfo({price:'6,000円', shipping:{buy:0, sell:500, note:'買取は元払い'}});
var t6 = __API.shipInfo({price:'定価（送料は当選後に案内）'});
""")
eq('送料680円を読む', rj("[t1.buy, t1.sell, t1.total]"), [680, 800, 1480])
eq('送料無料は0円', rj("[t2.buy, t2.sell, t2.total]"), [0, 800, 800])
eq('定価に送料込みの表記は二重に引かない（30th DMM）', rj("[t3.buy, t3.sell, t3.total]"), [0, 800, 800])
eq('定価に送料込みの表記は二重に引かない（151 1円）', rj("[t4.buy, t4.sell, t4.total]"), [0, 800, 800])
eq('shipping指定を優先', rj("[t5.buy, t5.sell, t5.total]"), [0, 500, 500])
eq('記載なしは800＋800の概算', rj("[t6.buy, t6.sell, t6.total, t6.estimated]"), [800, 800, 1600, True])

print('== 実質手取り（商品ごと） ==')
run("""
var byId = {};
__API.ITEMS.forEach(function(x){ byId[x.id] = x; });
""")
# 30th ポケセン: 7,200 → 17,000〜18,000、送料無料、買取送料800
eq('30th ポケセンは +9,700〜+10,200（12/7 16:30相場）',
   rj("[__API.netHand(byId['pokecen-30th-dec']).low, __API.netHand(byId['pokecen-30th-dec']).high]"),
   [9700, 10200])
# DMM 30th: msrp7,880（送料込み）→ 17,000〜18,000
eq('DMM 30thはnetProfit 11,820（買取20,500・送料の二重引きなし）',
   rj("[__API.netHand(byId['dmm-30th-dec2026']).low, __API.netHand(byId['dmm-30th-dec2026']).high]"),
   [11820, 11820])
# TSUTAYA中津（店頭）: 6,000→6,500〜7,000、往復燃料1,100円
eq('TSUTAYA中津は交通費1,100円を引いて -600〜-100',
   rj("[__API.netHand(byId['nakatsu-hd2']).low, __API.netHand(byId['nakatsu-hd2']).high]"),
   [-600, -100])
# 酒（resaleCheck）は純利益をそのまま使う
eq('山崎18年AmazonはresaleCheckの純利益19,900をそのまま使う（大黒屋12/13 箱有88,000）',
   rj("[__API.netHand(byId['amazon-yamazaki18']).low, __API.netHand(byId['amazon-yamazaki18']).high]"),
   [19900, 19900])
# 12/9 X横断調査で追加した3件（OP-13・ブラックボルト・インフェルノX）
eq('OP-13 ドラゴンスターは +9,420（送料1,000＋800・中央値なら+5,920）',
   rj("[__API.netHand(byId['other-20261209-dorasuta-op13']).low, __API.netHand(byId['other-20261209-dorasuta-op13']).high]"),
   [9420, 9420])
eq('ブラックボルト 福福トレカは +13,900（12/14 08:00 買取21,500・送料700＋800）',
   rj("[__API.netHand(byId['other-20261209-fukufuku-blackbolt']).low, __API.netHand(byId['other-20261209-fukufuku-blackbolt']).high]"),
   [13900, 13900])
eq('Luruna インフェルノXは +9,000（16:00の買取15,800・中央値なら+6,700）',
   rj("[__API.netHand(byId['other-20261209-luruna-infernox']).low, __API.netHand(byId['other-20261209-luruna-infernox']).high]"),
   [9000, 9000])
eq('イトーヨーカドー山崎18年は +12,240（箱なし買取80,000・送料660＋800）',
   rj("[__API.netHand(byId['itoyokado-yamazaki18']).low, __API.netHand(byId['itoyokado-yamazaki18']).high]"),
   [12240, 12240])
ok('イトーヨーカドー山崎18年は基準クリア（+5,000・10%以上）',
   run("__API.meetsPremiumRule(byId['itoyokado-yamazaki18']) && __API.meetsPremiumRule(byId['itoyokado-yamazaki18']).ok"))
eq('イトーヨーカドー山崎18年は購入履歴ハードル', run("__API.hurdleKey(byId['itoyokado-yamazaki18'])"), 'history')
# 12/11 08:00回で追加した4件（Amazon 30th招待・ガンギ テラスタルフェスex・DANDAN 151・DANDAN VSTARユニバース）
eq('Amazon 30th招待販売は +11,984（7,216円・送料無料・買取20,000）',
   rj("[__API.netHand(byId['amazon-30th-invite']).low, __API.netHand(byId['amazon-30th-invite']).high]"),
   [11984, 11984])
eq('Amazon 30th招待販売は招待制の対象限定', run("__API.hurdleKey(byId['amazon-30th-invite'])"), 'limited')
eq('ガンギ テラスタルフェスexは +10,200（5,500＋送料700＋買取送料800・買取17,200）',
   rj("[__API.netHand(byId['other-20261211-gangi-terrastal']).low, __API.netHand(byId['other-20261211-gangi-terrastal']).high]"),
   [10200, 10200])
eq('ガンギ テラスタルフェスexは会員登録のみ', run("__API.hurdleKey(byId['other-20261211-gangi-terrastal'])"), 'member')
eq('DANDAN 151は +37,600（5,800＋送料800＋買取送料800・12/13 16:00の買取45,000）',
   rj("[__API.netHand(byId['other-20261211-dandan-151']).low, __API.netHand(byId['other-20261211-dandan-151']).high]"),
   [37600, 37600])
eq('DANDAN VSTARユニバースは +18,800（5,500＋800＋800・買取25,900）',
   rj("[__API.netHand(byId['other-20261211-dandan-vstar']).low, __API.netHand(byId['other-20261211-dandan-vstar']).high]"),
   [18800, 18800])
eq('DANDAN 2件は購入履歴＋クレカ条件',
   rj("[__API.hurdleKey(byId['other-20261211-dandan-151']), __API.hurdleKey(byId['other-20261211-dandan-vstar'])]"),
   ['history', 'history'])
ok('12/11追加4件はすべて基準クリア（+5,000円・10%以上）',
   run("['amazon-30th-invite','other-20261211-gangi-terrastal','other-20261211-dandan-151','other-20261211-dandan-vstar'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
ok('OP-13・ブラックボルト・インフェルノX は基準クリア',
   run("['other-20261209-dorasuta-op13','other-20261209-fukufuku-blackbolt','other-20261209-luruna-infernox'].every(function(i){ return __API.meetsPremiumRule(byId[i]) && __API.meetsPremiumRule(byId[i]).ok; })"))
eq('PS5 Proは109,720（送料を二重に引かない・12/13 16:00の買取250,200）',
   rj("[__API.netHand(byId['nojima-fuku-ps5pro']).low, __API.netHand(byId['nojima-fuku-ps5pro']).high]"),
   [109720, 109720])
eq('30th BOX 20,000円での手取り（楽天ブックス 11,984／Luruna 11,340／チェルモ 17,000）',
   rj("[__API.netHand(byId['rakuten-30th-dec2026']).low, __API.netHand(byId['luruna-30th-2']).low, __API.netHand(byId['cherumo-30th-set']).low]"),
   [11984, 11340, 17000])
ok('30th BOXの受付中3件は12/13 16:00の買取20,000円でも基準クリア',
   run("['rakuten-30th-dec2026','luruna-30th-2','cherumo-30th-set'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
_ext = {x['id']: x for x in json.loads((HERE / 'data_other.json').read_text(encoding='utf-8'))}
eq('data_other.json: 12/11追加4件の実質手取り（Amazon 11,984／ガンギ 10,200／151 37,600／VSTAR 18,800）',
   [_ext['amazon-30th-invite']['netProfit'], _ext['other-20261211-gangi-terrastal']['netProfit'],
    _ext['other-20261211-dandan-151']['netProfit'], _ext['other-20261211-dandan-vstar']['netProfit']],
   [11984, 10200, 37600, 18800])
eq('data_other.json: ブラックボルトは 21,500円で netProfit 13,900',
   [_ext['other-20261209-fukufuku-blackbolt']['market']['high'], _ext['other-20261209-fukufuku-blackbolt']['netProfit']],
   [21500, 13900])
eq('data_other.json: 30th BOXの買取20,000円で DANDAN 11,000／しまむら 11,500、市場は18,800〜20,000',
   [_ext['other-20261207-dandan-30th']['netProfit'], _ext['other-20261208-shimamura-30th']['netProfit'],
    _ext['other-20261207-dandan-30th']['market']['low'], _ext['other-20261207-dandan-30th']['market']['high']],
   [11000, 11500, 18800, 20000])
# 12/11 16:00回で追加したエディオン エンタメ福袋（6BOX・シュリンク外し）
eq('エディオン スペシャルセット①は +23,300（35,800＋買取発送2,400・シュリンクなし6BOX合計61,500）',
   rj("[__API.netHand(byId['other-20261211-edion-set1']).low, __API.netHand(byId['other-20261211-edion-set1']).high]"),
   [23300, 23300])
eq('エディオン スペシャルセット②は +28,300（同・6BOX合計66,500）',
   rj("[__API.netHand(byId['other-20261211-edion-set2']).low, __API.netHand(byId['other-20261211-edion-set2']).high]"),
   [28300, 28300])
eq('エディオン2種は購入履歴のハードル',
   rj("[__API.hurdleKey(byId['other-20261211-edion-set1']), __API.hurdleKey(byId['other-20261211-edion-set2'])]"),
   ['history', 'history'])
ok('エディオン2種は基準クリア（+5,000円・10%以上）',
   run("['other-20261211-edion-set1','other-20261211-edion-set2'].every(function(i){ var m=__API.meetsPremiumRule(byId[i]); return m && m.ok; })"))
# 12/12 08:00回で補完したTCG SUCH 30th（Cueが入口だけ登録していた枠）
eq('TCG SUCH 30thは +11,000（7,200＋送料1,000＋買取発送800・買取20,000）',
   rj("[__API.netHand(byId['other-20261212-tcgsuch-30th']).low, __API.netHand(byId['other-20261212-tcgsuch-30th']).high]"),
   [11000, 11000])
ok('TCG SUCH 30thは基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261212-tcgsuch-30th']) && __API.meetsPremiumRule(byId['other-20261212-tcgsuch-30th']).ok"))
eq('data_other.json: TCG SUCH 30thのnetProfitと市場上限',
   [_ext['other-20261212-tcgsuch-30th']['netProfit'], _ext['other-20261212-tcgsuch-30th']['market']['high']], [11000, 20000])
eq('data_other.json: エディオン2種のnetProfit', 
   [_ext['other-20261211-edion-set1']['netProfit'], _ext['other-20261211-edion-set2']['netProfit']], [23300, 28300])
ok('実質手取りの根拠が読める文になる', '/送料' in run("__API.netHand(byId['pokecen-30th-dec']).basis") or '差額' in run("__API.netHand(byId['pokecen-30th-dec']).basis"))

print('== 掲載基準（+5,000円以上・10%以上） ==')
eq('30th ポケセンは基準クリア', run("__API.meetsPremiumRule(byId['pokecen-30th-dec']).ok"), True)
eq('プレミアムデッキ（Luruna）は基準割れ', run("__API.meetsPremiumRule(byId['luruna-pd30-2']).ok"), False)
eq('ハドウシーカーAmazon招待は基準割れ', run("__API.meetsPremiumRule(byId['amazon-hd']).ok"), False)
eq('相場未確認は判定なし', run("__API.meetsPremiumRule(byId['amazon-mega'])"), None)

print('== 家電・カメラ（other）も resaleCheck で掲載できる ==')
eq('other＋resaleCheckは採用',
   run("__API.qualifiedNonTcg({cat:'other', resaleCheck:{netProfit:50000, netReturnPct:40, lowLiquidationRisk:true, buyers:[{name:'A',url:'https://a.example/x',price:163000,public:true,reputable:true},{name:'B',url:'https://b.example/y',price:162000,public:true,reputable:true}]}}) !== null"),
   True)
eq('other＋resaleCheckなしは不採用', run("__API.qualifiedNonTcg({cat:'other'})"), None)

print('== 参加ハードル ==')
eq('ノジマ福袋は誰でも（国内在住は限定にしない）', run("__API.hurdleKey(byId['nojima-fuku-ps5pro'])"), 'free')
eq('山崎18年Amazon招待は対象限定', run("__API.hurdleKey(byId['amazon-yamazaki18'])"), 'limited')
eq('Lurunaは購入履歴', run("__API.hurdleKey(byId['luruna-pd30-2'])"), 'history')
eq('ポケセンは本人認証で対象限定', run("__API.hurdleKey(byId['pokecen-30th-dec'])"), 'limited')
eq('身分証にマイナンバーカードと書いてあるだけの中津は対象限定にしない', run("__API.hurdleKey(byId['nakatsu-hd2'])"), 'member')
eq('マイナンバーカードで本人認証なら対象限定', run("__API.hurdleKey({cond:'マイナンバーカードで本人認証済みの人のみ'})"), 'limited')
eq('「購入履歴などの条件なし」は購入履歴にしない（DMM 151）', run("__API.hurdleKey(byId['dmm-151-1yen'])"), 'member')
eq('「購入履歴は不要」は購入履歴にしない（Amazon招待リクエスト）', run("__API.hurdleInfo(byId['amazon-hd']).history"), False)
eq('「購入履歴…条件は記載なし」は購入履歴にしない（MuseのPS5注記）',
   run("__API.hurdleInfo({cond:'日本国内在住', memberNote:'購入履歴・会員登録・クレカ必須条件は記載なし（不要とは断定できず）', needsMember:false}).history"), False)
eq('「購入履歴が必要」は購入履歴（対照）', run("__API.hurdleInfo({cond:'この店で購入履歴が必要'}).history"), True)
eq('30thポケセンは2027年以降のお届け', run("__API.hurdleInfo(byId['pokecen-30th-dec']).later"), True)
eq('DMM 30thは2027年配送ではない', run("__API.hurdleInfo(byId['dmm-30th-dec2026']).later"), False)
ok('ハードルの説明文に規約の注意が出る', '転売' in run("__API.hurdleText(byId['nojima-fuku-ps5pro'])") or '誰でも' in run("__API.hurdleText(byId['nojima-fuku-ps5pro'])"))

print('== 並べ替え・カード表示 ==')
run("__API.state.sort = 'net';")
eq('実質手取り順の先頭はPS5 Pro（106,520円）',
   run("__API.ITEMS.slice().sort(__API.sortItems)[0].id"), 'nojima-fuku-ps5pro')
ok('カードに実質手取りの行が出る', '実質手取り' in run("__API.cardHtml(byId['pokecen-30th-dec'])"))
ok('基準割れのカードに注意書きが出る', '基準割れ' in run("__API.cardHtml(byId['luruna-pd30-2'])"))
ok('カードに参加ハードルのバッジが出る', '購入履歴' in run("__API.cardHtml(byId['luruna-pd30-2'])"))
run("__API.state.sort = 'deadline';")


# 12/12 16:00回で追加した2件（福岡・粕屋町の店頭抽選／POTATO KING 30th）
eq('フタバ図書 TERAイオンモール福岡店は シュリンク外し16,000〜17,200で実質+5,800〜+7,000（往復燃料3,000円・下道採用）',
   rj("[__API.netHand(byId['other-20261212-futaba-terafukuoka-30th']).low, __API.netHand(byId['other-20261212-futaba-terafukuoka-30th']).high]"),
   [5800, 7000])
ok('フタバ図書 粕屋町は福岡・九州タブに入る',
   run("__API.kyushuSet().some(function(x){ return x.id === 'other-20261212-futaba-terafukuoka-30th'; })"))
ok('フタバ図書 粕屋町は基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261212-futaba-terafukuoka-30th']) && __API.meetsPremiumRule(byId['other-20261212-futaba-terafukuoka-30th']).ok"))
eq('POTATO KING 30thは +11,120（7,200＋送料880＋買取発送800・買取20,000）',
   rj("[__API.netHand(byId['other-20261212-potatoking-30th']).low, __API.netHand(byId['other-20261212-potatoking-30th']).high]"),
   [11120, 11120])
eq('POTATO KING 30thは購入履歴ハードル', run("__API.hurdleKey(byId['other-20261212-potatoking-30th'])"), 'history')
eq('data_other.json: 新規2件のnetProfitと市場上限',
   [_ext['other-20261212-potatoking-30th']['netProfit'], _ext['other-20261212-futaba-terafukuoka-30th']['market']['high']], [11120, 17200])

# 12/13 08:00回: 相場はほぼ据え置き。ノジマ福袋の全9種とイトーヨーカドー洋酒3本の判定を注記に残す
eq('12/13 16:00のPS5 Pro福袋の手取りは109,720（買取250,200・+1,600）',
   rj("[__API.netHand(byId['nojima-fuku-ps5pro']).low, __API.netHand(byId['nojima-fuku-ps5pro']).high]"),
   [109720, 109720])
ok('ノジマ福袋の注記に全9種ラインナップとNo.4（Switch2 日本語・国内専用）の赤字が出る',
   run("byId['nojima-fuku-ps5pro'].note.indexOf('No.4') >= 0 && byId['nojima-fuku-ps5pro'].note.indexOf('赤字') >= 0"))
ok('基準割れの注記にイトーヨーカドー響21年・白州18年（箱なしで逆ザヤ）が入る',
   ('イトーヨーカドー響21年' in html) and ('白州18年（箱なし62,000〜65,000円）' in html))
ok('DATA_ATが2026-12-14 08:00に更新されている', "DATA_AT = new Date('2026-12-14T08:00:00+09:00')" in html)
ok('フッターの時点表示が2026-12-14 08:00になっている', '情報は2026-12-14 08:00時点' in html)

# 12/13 16:00回: 福岡・筑紫野（シュロアモール）の30th追加入荷抽選を追加
eq('ツタヤ積文館シュロアモール店は シュリンク外し16,000〜17,200で実質+6,000〜+7,200（往復燃料2,800円・下道採用）',
   rj("[__API.netHand(byId['other-20261213-shiroamall-30th']).low, __API.netHand(byId['other-20261213-shiroamall-30th']).high]"),
   [6000, 7200])
ok('ツタヤ積文館シュロアモール店は受付終了で九州タブから外れる',
   run("!__API.kyushuSet().some(function(x){ return x.id === 'other-20261213-shiroamall-30th'; })"))
ok('ツタヤ積文館シュロアモール店は基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261213-shiroamall-30th']) && __API.meetsPremiumRule(byId['other-20261213-shiroamall-30th']).ok"))
eq('data_other.json: シュロアモールの買取上限17,200円と締切12/13 21:45',
   [_ext['other-20261213-shiroamall-30th']['market']['high'], _ext['other-20261213-shiroamall-30th']['deadline']],
   [17200, '2026-12-13T21:45:00+09:00'])
ok('イトーヨーカドー山崎18年の注記に受付終了（12/13 11:59）が入る',
   '受付は12/13 11:59で終了' in run("byId['itoyokado-yamazaki18'].market.note"))


# 12/14 08:00回: 大分市・TSUTAYA森町店の30th新春再販抽選（12/13に静岡県と誤判定したものを訂正して追加）
eq('TSUTAYA森町店（大分市）は シュリンク外し16,000〜17,200で実質+7,900〜+9,100（往復燃料900円・下道採用）',
   rj("[__API.netHand(byId['other-20261214-morimachi-30th']).low, __API.netHand(byId['other-20261214-morimachi-30th']).high]"),
   [7900, 9100])
ok('TSUTAYA森町店は大分マップ（大分県内タブ）に入る',
   run("__API.mapSet().some(function(x){ return x.id === 'other-20261214-morimachi-30th'; })"))
ok('TSUTAYA森町店は基準クリア（+5,000円・10%以上）',
   run("__API.meetsPremiumRule(byId['other-20261214-morimachi-30th']) && __API.meetsPremiumRule(byId['other-20261214-morimachi-30th']).ok"))
eq('data_other.json: TSUTAYA森町店の買取上限17,200円と締切12/20 12:00',
   [_ext['other-20261214-morimachi-30th']['market']['high'], _ext['other-20261214-morimachi-30th']['deadline']],
   [17200, '2026-12-20T12:00:00+09:00'])
ok('TSUTAYA森町店の注記にVポイントカードとシュリンク外しが出る',
   ('Vポイントカード' in run("byId['other-20261214-morimachi-30th'].cond")) and ('シュリンクを外して' in run("byId['other-20261214-morimachi-30th'].cond")))
ok('30th BOXの12/14 08:00相場（20,000・シュリンクなし17,200）が入る',
   ('12/14 08:00' in run("byId['rakuten-30th-dec2026'].market.note")) and ('17,200' in run("byId['rakuten-30th-dec2026'].market.note")))
ok('VSTARユニバースの注記に25,900とRUVOの裏取りが出る',
   ('25,900' in run("byId['other-20261211-dandan-vstar'].market.note")) and ('RUVO' in run("byId['other-20261211-dandan-vstar'].market.note")))

print('\n' + ('FAILED %d checks' % _fail if _fail else 'ALL %d checks passed' % _pass))
sys.exit(1 if _fail else 0)
