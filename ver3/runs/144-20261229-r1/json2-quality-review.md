# 144 JSON2 意味監査

WORK_JSON2_QUALITY=PASS

当該RUN JSON1.1の全7節80語を、token_id/token_index/surface/lemma_raw/morph_raw/lexeme/morph_segmentsと逐語訳に照合。必須キー型・配列確認、lexeme null0件。Strongは実キーstrong_numberのみ。原文・lemma・形態・IDを変更していない。語IDの空きも補完しない。接続詞、冠詞、前置詞、接尾辞人称を反映。33:18使役命令と願いの小辞、19節の明示一人称・使役・恵む/憐れむの反復、20節能力否定と生の帰結、21節ニファルの立つ指示、22節時間句と保護、23節能動の見る/ニファル受け身と複数形の顔を文脈で監査。80訳すべて文脈から日本語化し、空欄・ヘブライ語転記・lookup miss・fallback・仮文0件。

私訳7件を逐語訳と構文に全件照合。栄光と善さは同一語にしない。神の顔・手・後ろを語義から無理に消さず、解剖学的実体や過去を振り返るという語義を断定しない。本文の予告・指示を実施済みの出来事としない。神の主体的な恵みの反復から後世の救済論全体を断定しない。

節詳説7・各節固有デボーション7（全件sources=[]）、チャンク2（連続refs/after_ref一致）、全体研究3を本文との根拠関係で配置。反復・汎用仮文・禁止表現なし。日本語段落をヘブライ語で開始しない。独自文学/文法観察のsourcesは空、内部JSON参照を読者向け出典にしない。

実地確認：Osborn/Hatton A Handbook on Exodus（UBS1999）33:19をTIPsで開き、glory/goodnessの区別と名の宣言を確認。Rashi33:20–23をChabad所載注解で開き、21節のpeshatとmidrashの明示的区別、22節の保護の言い換え、23節のテフィリン結び目伝承を別水準で確認。Gregory of Nyssa Life of Moses II.249–256抜粋をUECFで開き、岩/覆い/後ろと従うことを確認、CatholicLibrary II.249–250の本文でも照合。後代のキリスト教的受容をヘブライ語の辞書的意味や歴史的再現と混同しない。引用転載せず短く要約。未確認の版頁URL・飾りの出典0件。各使用資料は対応項目sourcesへ。

実JSON1/1.1/2に本番validate_json2.py実行、STRUCTURE_PASS 7節。JSON1hash0425e981ed551da3ed4576f6932e0fb4dcc59121092cb314863c55d879a3f81d転記。JSON1.1正規化hash6fe8f78d113ac24a861cfa567a895e7ff49d95d1d9cd97604021e50412b6ce37。構造PASSとWorkの上記全件意味監査PASSを区別。
