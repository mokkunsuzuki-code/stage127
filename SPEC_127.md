SPEC_127 — Reliable Delivery (ACK/NACK + Retransmission / QUIC-like)

MIT License — © 2025 Motohiro Suzuki

---

## 0. 目的（Purpose）

Stage126 までの QSP（Quantum-Safe Protocol）は、
- 暗号化（AES-GCM）
- QKDKeyPool による鍵管理
- 非同期フレーム通信
- エラー処理・fuzz耐久

を備えた「安全な通信」を実現した。

Stage127 では **信頼性（Reliability）** を追加し、
**QUIC/TCP のように「失敗しない配送」** を最小構成で実装する。

本ステージの目標は以下：

- フレーム欠落を検出できる
- 欠落を通知（ACK/NACK）
- 必要なフレームだけ再送
- 重複を排除
- 順序通りにアプリへ渡す
- サーバーが攻撃・異常で落ちない

※ 暗号方式・鍵管理方式は Stage126 をそのまま継承する。

---

## 1. 非ゴール（Non-goals）

Stage127 では以下は **実装しない**：

- 本格的な輻輳制御（BBR / CUBIC 等）
- 0-RTT / ハンドシェイク高速化
- マルチパス / コネクションマイグレーション
- 鍵更新・前方秘匿の再設計

→ 信頼性の「核」に集中する。

---

## 2. 用語定義

| 用語 | 説明 |
|----|----|
| Frame | QSP の送受信単位（Header + Payload） |
| stream_id | 論理ストリーム識別子 |
| seq | ストリーム内の連番 |
| in-flight | 送信済みだが ACK 未受信のフレーム |
| ACK | 受信確認 |
| NACK | 欠落通知 |
| RTO | 再送タイムアウト |
| dedupe | 重複排除 |

---

## 3. フレームヘッダ（Stage126 継承）

Stage127 では Stage126 の `QSPFrameHeader` をそのまま使用する。

version: 1 byte
frame_type: 1 byte
stream_id: 1 byte
seq: 1 byte
payload_len: 4 bytes

yaml
コードをコピーする

`seq` が **信頼性制御の中核キー** となる。

---

## 4. frame_type 拡張（Stage127）

Stage126:

- HANDSHAKE = 1
- TEXT = 2
- FILE = 3
- ERROR = 0xEE
- CLOSE = 0xFF

Stage127 で追加：

- ACK  = 0xA1
- NACK = 0xA2

---

## 5. 暗号と再送の重要ルール（必須）

AES-GCM は再暗号化すると IV / TAG が変化する。

### Stage127 ルール

- データフレーム（TEXT/FILE）は **初回送信時に payload を固定保存**
- 再送時は **同一 frame_bytes を再送**
- 鍵は **初回送信時に1本だけ消費**
- 再送では鍵を消費しない
- 受信側は `(stream_id, seq)` で重複排除

---

## 6. ACK フレーム仕様

### 6.1 目的
受信側が「受信済みフレーム」を送信側へ通知する。

### 6.2 ACK payload（JSON）

```json
{
  "session_id": "uuid",
  "stream_id": 1,
  "ack_ranges": [[0, 3], [5, 7]],
  "largest_acked": 7,
  "ack_delay_ms": 12,
  "timestamp": 1765.123
}
6.3 ACK 送信条件
受信後、最大 ack_delay_ms（例: 25ms）までまとめて送信

ギャップ発生時は即送信してもよい

7. NACK フレーム仕様
7.1 目的
欠落フレームを即座に通知し、再送を促す。

7.2 NACK payload（JSON）
json
コードをコピーする
{
  "session_id": "uuid",
  "stream_id": 1,
  "missing_ranges": [[4, 4], [8, 9]],
  "largest_seen": 9,
  "timestamp": 1765.456
}
7.3 NACK 送信条件
seq が飛んで到着した瞬間

例：0,1,2 → 次に 4 が到着 → missing=[3]

8. 送信側：再送制御（Retransmission）
8.1 送信台帳（必須）
キー：(stream_id, seq)

保持情報：

frame_bytes

sent_at

retry_count

acked

8.2 再送トリガ
NACK ベース再送

missing_ranges に含まれる seq を即再送

RTO タイムアウト再送

初期 RTO = 300ms

再送ごとに RTO × 2

最大 RTO = 5s

8.3 再送上限
MAX_RETRY = 5

超過時：

ERROR（DELIVERY_FAILED）

セッション終了

9. 送信ウィンドウ制御
MAX_INFLIGHT_PER_STREAM = 32

in-flight が上限に達したら送信停止

ACK 到着で再開

10. 受信側：重複排除と順序制御
10.1 重複排除
(stream_id, seq) が既に存在 → 破棄

ただし ACK は返す

10.2 順序制御（in-order delivery）
expected_seq[stream_id] を保持

到着順が前後しても reorder_buffer に保存

欠落が埋まったら順に deliver

11. ハンドシェイク拡張（Stage127）
json
コードをコピーする
{
  "client_id": "uuid",
  "protocol": "QSP-127",
  "timestamp": 1765.0,
  "features": {
    "ack": true,
    "nack": true,
    "ack_delay_ms": 25,
    "max_inflight_per_stream": 32,
    "max_retry": 5
  }
}
12. ERROR フレーム拡張理由
Stage125/126 に加え、以下を追加：

DELIVERY_FAILED

PROTOCOL_VIOLATION

FLOW_CONTROL

13. テスト要件（Success Criteria）
13.1 正常系
TEXT 送信 → ACK 受信 → in-flight が 0

13.2 欠落テスト
意図的に 1 フレーム drop

NACK → 再送 → 正常復旧

13.3 ベンチ
50 フレーム連続送信

全 ACK 回収

13.4 fuzz
ACK/NACK の破損データでもサーバーが落ちない

14. ステージ位置づけ
Stage127 は QSP における：

「安全（Stage126）」＋「信頼性（Stage127）」

を完成させる重要ステージである。

次ステージでは、

混雑制御

マルチストリーム最適化

FILE 分割転送

へ進む。

License
MIT License
© 2025 Motohiro Suzuki