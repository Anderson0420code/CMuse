# CMuse 語言簡介（v0.1）

CMuse 是一門 C 風格的小型程式語言：大括號、型別寫在前面、熟悉的控制流，
但拿掉了 C 的指標和手動記憶體管理。它有兩條編譯路徑：

```
原始碼 (.cm)
   │
   ├─ Lexer ──► Parser ──► AST ──► Bytecode Compiler ──► Stack VM   （cmuse run）
   │
   └─ Lexer ──► Parser ──► AST ──► C Codegen ──► C99 + tagged-value runtime ──► gcc/clang
```

## 快速開始

```sh
python3 cmuse.py run   examples/hello.cm     # 用 VM 執行
python3 cmuse.py dis   examples/hello.cm     # 看 bytecode
python3 cmuse.py build examples/hello.cm     # 產生 hello.c
gcc -std=c99 hello.c -o hello && ./hello     # 編譯成原生執行檔
python3 cmuse.py check examples/hello.cm     # 只做語法與編譯檢查
```

## 程式結構

一個 `.cm` 檔由函式定義和頂層敘述組成。頂層敘述會依序執行；
若檔案只有函式定義、且有 `main`，會自動呼叫 `main()`。

```c
// 這是註解
/* 這也是註解 */

int add(int a, int b) {
    return a + b;
}

int main() {
    println(add(2, 3));   // 5
    return 0;
}
```

## 型別

| 型別 | 說明 | 字面值 |
|---|---|---|
| `int` | 64 位元整數 | `42`、`-7` |
| `float` | 雙精度浮點 | `3.14` |
| `bool` | 布林 | `true`、`false` |
| `str` | 字串（UTF-8） | `"hello\n"` |
| `T[]` | 陣列 | `[1, 2, 3]` |
| `void` | 無回傳值（函式用） | — |

變數宣告：

```c
int x = 5;
float pi = 3.14159;
str name = "Li";
int[] nums = [1, 2, 3];
let y = x * 2;        // let：型別推斷
```

## 運算子

- 算術：`+ - * / %`（`int / int` 為整數除法；`%` 與 C 相同，向零截斷）
- 比較：`== != < <= > >=`
- 邏輯：`&& || !`（`&&`、`||` 短路求值）
- 賦值：`= += -=`，以及 `++ --`（前置與後置）
- 字串：`+` 可串接字串與任何型別（自動轉字串）
- 陣列：`+` 可合併兩個陣列

## 控制流

```c
if (x > 0) {
    println("positive");
} else if (x == 0) {
    println("zero");
} else {
    println("negative");
}

while (x < 10) { x++; }

for (int i = 0; i < 10; i++) {
    if (i == 3) { continue; }
    if (i == 7) { break; }
    println(i);
}
```

## 函式

```c
int fib(int n) {
    if (n < 2) { return n; }
    return fib(n - 1) + fib(n - 2);   // 遞迴沒問題
}

void greet(str name) {
    println("Hello, " + name);
}
```

函式可以先用後定義（編譯器會先收集所有函式簽名）。參數個數錯誤會在編譯期報錯。

## 陣列

```c
int[] a = [5, 3, 8];
push(a, 1);          // [5, 3, 8, 1]
a[0] = 9;            // [9, 3, 8, 1]
println(len(a));     // 4
println(pop(a));     // 1
println(a);          // [9, 3, 8]
```

陣列是參考型別：傳進函式後修改會反映到外面（排序函式可以直接改原陣列）。

## 內建函式

| 函式 | 說明 |
|---|---|
| `print(x, ...)` | 輸出（不換行） |
| `println(x, ...)` | 輸出並換行，多個參數以空白分隔 |
| `len(x)` | 陣列長度或字串長度 |
| `str(x)` | 轉成字串 |
| `int(x)` | 轉成整數（字串會被解析） |
| `float(x)` | 轉成浮點 |
| `push(arr, x)` | 在陣列尾端加入元素 |
| `pop(arr)` | 取出並回傳最後一個元素 |
| `exit(code)` | 結束程式 |

## 作用域

- 區塊 `{ }` 內宣告的變數只在該區塊有效，內層可以遮蔽外層同名變數。
- 頂層宣告的變數是全域變數，函式內可以讀寫。
- 函式內未宣告就賦值的名字會被當成全域變數。

## 編譯鏈

| 階段 | 檔案 | 說明 |
|---|---|---|
| Lexer | `cmuse/lexer.py` | 原始碼 → token |
| Parser | `cmuse/parser.py` | token → AST（遞迴下降） |
| Bytecode Compiler | `cmuse/compiler.py` | AST → stack-machine bytecode，含作用域解析與參數檢查 |
| VM | `cmuse/vm.py` | 執行 bytecode |
| C Codegen | `cmuse/cgen.py` | AST → C99，附 tagged-value runtime |
| CLI | `cmuse/cli.py` | `run` / `build` / `dis` / `check` |

兩條路徑（VM 與 C 後端）共用同一份語意：整數除法、`%`、字串串接、陣列列印格式都一致，
測試裡有跨後端比對（`tests/test_cmuse.py`）。

## 已知限制與下一步

- 還沒有 struct / class、模組系統、例外處理。
- 型別宣告目前是文件與未來檢查的依據，v0.1 執行期使用 tagged value，不做靜態型別強制。
- C 後端的字串配置不回收（v0.1 刻意簡化），長跑程式請用 VM 或等 GC 版。
- 規劃中：`struct`、字串插值 `f"...{x}..."`、標準函式庫（檔案 I/O）、最佳化 pass。
