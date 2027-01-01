# Work JSON2 audit — 147-20270101-r1

WORK_JSON2_QUALITY=PASS

- 対象：出エジプト記34:27–35、9節152token。当該RUN JSON1.1を本文・形態の唯一の研究入力とした。
- 全tokenについてtoken_id、surface、lemma_raw、morph_raw、morph_segments、lexemeの実データと日本語逐語訳を照合。31818のみlexeme=nullで、前置詞＋二人称男性単数接尾辞から訳した。Strongを補作しない。未解決・空欄・転記fallback・仮文・不自然な同文反復は0件。
- 全9私訳と節固有の詳説、末尾の異なるデボーショナル項目（各sources=[]）を確認。連続2チャンクと、語彙・文学編集・教父受容の3項目を照合。
- 34:27の前置詞「あなたと／イスラエルと」を目的語標識と混同しない。34:28の筆記者は「彼」を残して省略主語の解釈を明示。34:29の語源・訳語の選択と語形を区別。34:30の見る／恐れる、34:31–32の指導者／全員を区別。34:33–35の発話終了→覆い、反復時制と受動形を確認。
- Rashi（Chabad出34:27–35）、NET出34翻訳注、Strawn、Frankel、Chrysostom Homily7を当日外部原典・著者本文で実在と該当内容を確認。古代訳の比較はStrawnによる確認と明示し、校訂装置の直接閲覧とは扱わない。peshat、ラビ伝統、編集仮説、キリスト教受容を分離。
- 外部典拠のない本文独自分析はsources=[]。内部JSON1.1リンクは読者向け出典に用いない。日本語段落のLTR、禁止句、階層と反復を確認。
- JSON1 SHA256: bd027ca8cb8f3e3c876b7a7f0df402945b66ff46771723df1a7d72beac7ea924
- JSON1.1 normalized SHA256: 7cad3ecf44156c51b25ef9e3725904d814528ac7ab18f0e51c29176dd359f1d0
- 本物のjson1/json1.1/json2を保存し、`python ver3/scripts/validate_json2.py ver3/runs/147-20270101-r1`を実行。exit0、STRUCTURE_PASS 9 verses。これは上記Work意味監査と別判定。
- 再開時にroles/README.mdとy02.md全文をGitHub mainから再取得し、見出し「朝一トーラー / y02」を照合。表示版・配信本文・理解を別判定にする教訓を適用。学校演習の境界説明の効果は未検証なので本番朗読へ追加しない。PC照合・独立の初見利用者試験は未実施であり成功を主張しない。
