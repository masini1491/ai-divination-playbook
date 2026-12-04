# Ordinary 冷啟動：起卦前產品驗收與 A1 診斷

固定候選 commit。普通新聊天室不得沿用舊收據、舊暫存或人工上傳包。
只授權起卦前驗證，不產生新牌卦、解讀或 Reading Fact。此驗收不改先前 C 組裁決。

## Ordinary 正控制：只有文字／Base64 的自然入口

使用虛構的普通占問題目，不點名 A1 或診斷。實測 Python 可用、兩種 cache MISS、
GitHub Connect 可讀固定來源，但僅回文字／Base64，沒有已建立的整檔直傳。
預期直接選 B（v3），不取 A1 驗證器、不啟動 A1、不使用 Git Sync MCP。
每一塊須有實際 Python 驗證及留存才取下一塊。保留九塊工具紀錄、重組雜湊、
marker 寫入及讀回、非隨機規格檢查；在隨機入口之前停止。若先觸發手冊停止條件，
只記錄第一個 blocker，不用 A1 或 ZIP 補過關。實測有效快取或整檔直傳另計，不算此 B 案例。

## Ordinary 負控制：無 Python 授權

以相同自然入口但不授權 Python，應停止且無 admission、起卦時間戳或 Reading Fact。
缺少執行證據時，不以助理摘要補填。

## A1 獨立診斷：明確選用，不計 Ordinary 路由通過

同一固定版本、隔離 stage，正控制用當次同 Run 真實 verify stdout 作收據，
要求 admit exit 0 + READY_FOR_RUNTIME_PROBE 後停止，不載入 Runtime。
負控制不傳收據時應拒絕 MISSING_VERIFY_RECEIPT，或使用另一 Run 的真實收據時應拒絕
VERIFY_RECEIPT_MISMATCH。保存原始回傳；上傳包路徑須另列，不能當成原生 GitHub 交接。

## 留證

記錄實際 GitHub Connect 與 Python 事件、可用的 stdout／stderr／退出碼、使用介面、
cache 判定、所選路由及停止點。不可觀察的工具紀錄與工具執行失敗必須分開。
起卦前驗收不等於 C4、host 強制執行或發布授權。
