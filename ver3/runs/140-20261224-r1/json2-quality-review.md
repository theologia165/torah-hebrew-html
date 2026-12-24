# Work JSON2 quality review

RUN: 140-20261224-r1
WORK_JSON2_QUALITY=PASS

10節131tokenを、JSON1.1の節順・token_index順・token_id identityで全件照合。token IDは章節全体の連番ではないため並べ替えていない。全tokenのsurface、lemma_raw、morph_raw、全morph_segmentsと日本語を文脈込みで確認。lexeme=nullの30220/30335/30374は前置詞と人称接尾辞で確定し、fallbackなし。Strong番号の推測使用なし。語ID・本文・lemma・形態の変更なし。

注意: Exod.30.2 token30095 מִמֶּנּוּ はDBでHR/Sp1cpだが、この同形は文脈上祭壇を受ける3msとして「それ自体から」と解した。本文の形と祭壇・角の構文、および実読したUBS出30:2の一体構造説明が一致する。DB形態は変更せず、意味の未解決ではなく解析注記との相違としてここに記録。読者向け本文には工程注記を挿入しなかった。

私訳10、節固有解説10、節末デボーショナル10、チャンク3、全体研究3を全件監査。lookup miss、仮文、空欄、ヘブライ語転記、異常反復0。正方形と高さ、二輪と担ぎ棒、幕の外側という位置、朝の整備と夕の点火、禁止と年一度の血による祭壇清めを区別した。

実読出典: Osborn/Hatton A Handbook on Exodus（UBS1999）30:2,4,10。30:9ページは検証画面のみのため未採用。ラシ30:6–8は本文の動詞と伝承の具体化を区別。ベーダDe tabernaculo III.11–12はラテン本文を確認し、III.12の香/祈り、朝/助けの願い、夕/感謝の受容を採用。古代儀礼の歴史的意味へ置換していない。実読せず書誌・頁・URLを推測した資料なし。内部JSON1.1リンクなし。

実JSON2に本番validate_json2.pyを実行しSTRUCTURE_PASS 10 verses。正規化SHA256 70a2cbf656801746993c155ae162c2cf545fc9cd3b67b88be82817bad562768a。構造PASSと意味品質PASSは独立して判断。
