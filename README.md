QSP Stage127 – ACK/NACK & Retransmission Control (QUIC-like)

## 概要
Stage127 では、これまでの QSP プロトコルに **ACK/NACK・再送制御** を導入し、
QUIC ライクな「信頼性のある暗号通信」を実装しました。

単なる暗号通信ではなく、

- フレーム単位の ACK / NACK
- 再送制御（retry）
- max_in_flight 制御
- セッション単位の安全な切断
- fuzz 耐性（不正フレームでもプロセスが落ちない）

を備えた **実運用レベルの通信制御層** です。

---

## Stage127 で追加された要素

### 通信制御
- ACK / NACK フレーム
- 再送制御（retry 回数制限）
- ACK timeout 制御
- in-flight フレーム管理

### セキュリティ
- 不正 frame type 検知
- header / length 異常の即遮断
- セッション単位の安全な切断
- fuzz テスト耐性（DoS/クラッシュ防止）

### QUIC 的設計思想
- 壊れたパケットは即破棄
- セッションは切るが、プロセスは落とさない
- 再送は最小限・制御付きで実行

---

## ディレクトリ構成

stage127/
├─ api/
│ ├─ qsp_server_async.py
│ └─ qsp_client_async.py
├─ transport/
│ └─ message_frame.py
├─ diagnostics/
│ └─ fuzz_tester.py
├─ qsp_core/
│ └─ qsp_108_protocol.py
├─ run_server127.py
├─ run_client127.py
├─ run_bench127_text.py
├─ run_fuzz127.py
├─ SPEC_127.md
└─ README.md

yaml
コードをコピーする

---

## 実行方法

### 1. サーバー起動
```bash
python3 run_server127.py
2. クライアント（単発送信）
bash
コードをコピーする
python3 run_client127.py
3. ベンチマーク（ACK付き TEXT）
bash
コードをコピーする
python3 run_bench127_text.py
4. fuzz テスト（耐攻撃性検証）
bash
コードをコピーする
python3 run_fuzz127.py
動作確認済み内容（事実）
TEXT 通信の正常復号

ACK 受信確認

再送制御の発動

ベンチマーク連続送信成功

fuzz 入力時の例外検知

サーバープロセスが落ちないことを確認

位置づけ
Stage127 は
「暗号通信」→「信頼性のある暗号通信」 への転換点です。

QUIC / HTTP3 の考え方を、
Python + 非同期 + 独自プロトコルで再構成しています。

License
MIT License

Copyright (c) 2025 Motohiro Suzuki

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.