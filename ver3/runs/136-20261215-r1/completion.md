# 136｜作業・障害記録
RUN: 136-20261215-r1。出エジプト記28:31–43。2026-12-15 JST。

## 本文品質
WORK_JSON2_QUALITY=PASS。13節・182語を全件監査。私訳13、節研究13、異なる受けとめ13、連続チャンク3、アリヤー研究4。UBS、ラシ、ベーダを実地確認し、本文の意味と受容史を区別。欠落・仮文・fallback・未解決語0。実JSON2の本番validate_json2.pyはSTRUCTURE_PASS。構造合格と意味監査は別。
JSON1.1正規化SHA256: 30e39c486bb8b4f5a0201c3154bbf8e6dfd7c5f1f9182b97f15442ebb26921ba

## 音声障害
- 失敗工程: primary PocketTorah build_audio.py。Actions 49547503788 / job 152552564050。
- 確定したエラー: MAPPING: label count 181 incompatible with word count 182。
- 対象: Tetzaveh-3、全13節。JSON1.1の朗読対象182語に対し語位置ラベル181個。最初の分割前に停止。
- 直前成功: JSON2_COMPOSED。本文同一性・hash・全13HTML生成合格。
- 未確定: 対応不足の語、元ラベル作成の原因、原音の物理欠損の有無。ラベル差だけから物理欠損と断定しない。
- 試行: 本番初回1回失敗。同一操作の無根拠な再試行なし。
- 修正: 不一致を全対象refのfailed_versesとしてPARTIAL manifestへ記録。語位置の推測・切出し・別節の代用なし。既存fallback方針は変更せず、非物理障害としてTTSを禁止したまま正常な独立媒体の配信を続ける。
- 検証: test_audio_primary_module.py（不足181/過剰184とも全13節計上・音声生成なし・fallback禁止）、test_audio_quality.py全11件、test_audio_fallback_policy.py、test_handoff_contract.py合格。
- 再開: この修正後、同じRUNのActionsでPARTIAL配信へ進む。現時点でNotion・画像・Gmailは未完了。production next_sequence=136を維持。
- 残作業: 原音の実音声と全語の照合、ラベル対応の特定、hash固定の補正と再検品。合格した節別音声のみ同じRUN・同じNotionページへ後日追加。画像生成・目視QA・R2、正常媒体のNotion配信、未完了Gmailの実送信とSent確認。

## 再開時の追加障害と修正
- Actions 49549002452: FileNotFoundError、audio-boundary/usage.json。実装音声0節のためobserve()が使用量台帳を保存せず、finish()でhashを取れなかった。
- 修正: 空のjob一覧でも初回のrun_id/requests=[]/cache={}を保存し、既存使用量は保持。欠落音声もemail_disclosure_requiredへ含める。
- 回帰: test_audio_boundary.py全15件合格。0節時API0回、報告はUNRESOLVED、full_content_verified=false、欠落refを保持し、DELIVER_CURRENT最終化を確認。既存予約・cacheの保持も確認。
- 音声の対応不足の原因解明・修復は未完了のまま。配信工程の停止だけを修正し、同じRUNで再開。
