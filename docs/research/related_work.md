# 関連研究の体系整理: machine/tape, BFF, 自複製人工化学

## 1. 問題設定

本プロジェクトで扱う中心問題は「自己複製子をあらかじめ設計して置く」のではなく、ランダムまたは弱く構造化された相互作用場から、記述（tape/program）と実行器（machine/interpreter/catalyst）の関係がどのように立ち上がるかである。

Ikegami & Hashimoto の machine-and-tape model は、機械と記述テープを分離しつつ、テープが機械を符号化し、機械がテープを読み書きする二重の依存関係を人工化学として実装したもの。BFF は、命令列自身がデータでもある自己改変プログラム群の soup から self-replicator が立ち上がることを示した近年の計算基盤実験である。

## 2. 研究系譜

### A. 論理的自己複製: von Neumann 型

- von Neumann の self-reproducing automata は、構成器と記述テープを分けることで、自己参照・観測・コピーの問題を回避する基本図式を与えた。
- Ikegami & Hashimoto はこの分離を人工化学に落とし込み、「テープが機械を記述し、機械がテープを複製・編集する」状況で、ノイズがどのように符号化系の安定化を促すかを調べた。

### B. 化学的・ネットワーク的自己複製: hypercycle / autocatalytic set

- Eigen & Schuster の hypercycle は、複数の複製単位が相互に複製を促進する閉ループを中心概念にした。
- Kauffman 系の autocatalytic set / reflexively autocatalytic and food-generated network では、個体単位ではなく反応ネットワークの閉包性と触媒性が生命的秩序の単位になる。
- machine/tape model の重要点は、machine-only loop や tape-only loop ではなく、machine loop と tape loop が相互に必要になる点にある。

### C. デジタル生命: Tierra / Avida

- Tierra と Avida は、assembly-like なプログラムがメモリ上で複製・寄生・進化する古典的デジタル生命系である。
- ただし多くの場合、ancestor replicator を初期投入する。したがって「pre-life から replicator が出る」よりも、「life dynamics の中で複製機構が変化する」実験に近い。

### D. 計算人工化学: lambda calculus / AlChemy / combinatory logic

- Fontana の AlChemy は、lambda calculus の関数同士の適用を反応とみなし、autocatalytic organization が生じることを示した。
- BFF 論文でも、BFF soup は Fontana 型の Turing gas / primordial soup として位置づけられる。

### E. BFF: self-modifying program soup

- BFF は Brainfuck を拡張し、input/output stream の代わりに同一 tape 上の read/write head 間コピー命令を導入する。
- program と data が同じ byte tape にあり、ランダムな program pair を連結して実行し、分割して soup に戻す。
- 明示的な fitness function や外部目標なしでも、相互作用と自己改変だけから self-replicator が出る。
- 長い tape や 2D soup でも類似の transition が観測される。

## 3. Ikegami & Hashimoto の machine-and-tape model の要点

### 基本要素

- tape: 7-bit circular bit string。
- machine: 16-bit object。4-bit head、4-bit tail、8-bit transition table を持つ。
- machine は tape 上の head/tail motif を見つけると、その間の reading frame を transition table に従って読み書きする。
- 読み書き後の tape は新しい tape として残り、その tape から新しい machine が翻訳される。

### 2種類の error

- passive error: 外部ノイズによる確率的 bit flip。
- active error: machine の deterministic rewriting によって、元 tape と異なる tape が生じること。

### 観測された相転移

- 低ノイズ: 1 machine + 1 tape または小さな loop の minimal self-replicating loop が生じる。active error はほぼゼロ。
- 中程度ノイズ: parasite network による不安定化の後、外部ノイズを切っても維持される core network が生じる。active error が高いまま維持される。
- 高すぎるノイズ: 複雑な core ではなく単純な replicator へ戻る、または崩壊しやすい。

## 4. 本リポジトリでの実験仮説

1. OpenCLAW で多数の seed / parameter sweep を回し、低ノイズで minimal loop、中ノイズで active-error core、高ノイズで単純化または崩壊という相図を再現・探索する。
2. BFF と比較するため、個体 self-replication だけでなく、集団内 token / tape / machine の多様性低下、dominant family の交代、寄生・hyper-parasite 的反応枝を測る。
3. 重要な観測量は final diversity ではなく、外部ノイズを切った後も active error と反応 cycle が維持されるかである。

## 5. 今回の実装上の簡略化

- Ikegami & Hashimoto と同じ 7-bit tape / 16-bit machine を使う。
- source はまず fixed source=0 とし、後続実験で random source を追加する。
- population update は論文の濃度式を、有限個体の multinomial birth/death process として実装する。
- core 判定は暫定的に「noise-off 後に diversity、readable pairs、active error、reaction cycles が残ること」とする。

## 6. 次の改善点

- source update を論文に近づける。
- reaction coefficient と death coefficient を完全に論文式へ寄せる deterministic population mode を追加する。
- BFF CPU mini-soup を同一 CLI に追加し、machine/tape core と BFF replicator takeover を同じ指標で比較する。
- OpenCLAW 側では、seed sweep、artifact review、promising core の graph inspection を agent loop にする。
