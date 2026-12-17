# CMuse 🦙

一門 C 風格的小型程式語言，附完整編譯鏈：Lexer → Parser → AST → Bytecode VM，
以及一條產生 C99 的後端。由 Llama.CMuse 為 Li 在一夜之間打造。

```c
#include <muse.h>   // 不需要，這行只是情懷

int fib(int n) {
    if (n < 2) { return n; }
    return fib(n - 1) + fib(n - 2);
}

int main() {
    for (int i = 0; i < 15; i++) {
        print(fib(i));
        print(" ");
    }
    println("");
    return 0;
}
```

## 用法

```sh
python3 cmuse.py run   examples/fib.cm        # VM 執行
python3 cmuse.py dis   examples/fib.cm        # 反組譯 bytecode
python3 cmuse.py build examples/fib.cm        # 產生 fib.c
gcc -std=c99 fib.c -o fib && ./fib            # 原生執行檔
python3 -m unittest discover -s tests         # 跑測試
```

語言說明見 [LANG.md](LANG.md)。範例在 `examples/`：hello、fib、fizzbuzz、arrays（泡沫排序）。

## 結構

```
cmuse/
  lexer.py      詞法分析
  parser.py     語法分析（遞迴下降）
  ast_nodes.py  AST 節點
  compiler.py   bytecode 編譯器
  vm.py         stack VM
  cgen.py       C99 後端
  cli.py        命令列介面
examples/       範例程式 (.cm)
tests/          單元測試（含 VM 與 C 後端輸出比對）
```
