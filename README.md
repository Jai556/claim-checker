# ![Claim Checker](docs/claim-checker.svg)

**A store allows returns for 7 days. The AI promises 30.** Claim Checker spots the difference and shows the store’s exact rule.

Give it a short policy and an AI reply. It checks each statement, explains the result, and can flag a step the reply left out. It runs offline with **Python 3.10 or newer**. No extra packages or API key needed.

## 🚀 Try it in one minute

Download and unzip the project, or clone it with Git. Open the folder that contains [main.py](main.py) in a terminal such as PowerShell. Run this command to see **7 examples**.

```sh
python main.py --examples
```

To run all **35 tests**, use this command.

```sh
python -m unittest -v
```

If your computer uses `python3` instead of `python`, use that name in each command.

## 🧩 One answer, three claims

A **policy** is the set of rules the store follows. A **claim** is one thing the AI says that we can check. A **verdict** is the result for that claim.

![Mind map. The store offers free pickup and a 7-day return window. Free pickup is supported, 30 days is contradicted, and free delivery is unsupported.](docs/verdict-map.svg)

The answer gets **🔵 MIXED** because the claims got different verdicts. **Unsupported** means the checker could not confirm the claim. Delivery might still be free.

**Try a fix.** Change the answer to “Pickup is free. The return window is 7 days.” Both claims now get **SUPPORTED**.

## 🟢 Check your own answer

```sh
python main.py
```

1. Press **Enter** to choose option **1**.
2. At **Reference policy**, paste the store’s rules and press Enter.
3. At **AI answer**, paste the reply and press Enter again. The results appear straight away.

Try the same example from the mind map. Copy one line at a time. Quotes are optional.

**Reference policy**

```text
Pickup is free. The return window is 7 days.
```

**AI answer**

```text
Pickup is free. The return window is 30 days. Delivery is free.
```

**Reason** explains the verdict. **Evidence** quotes the policy when the checker finds a match or a conflict.

| Key | What happens |
| --- | --- |
| **Enter** | Start the first check or repeat the last mode. |
| **1** | Enter the policy and answer separately. |
| **2** | Paste a full command. |
| **3** | See all seven examples. |
| **4** | Return to the menu, even halfway through a check. |
| **exit** | Close the program. |

<details>
<summary><strong>🛠️ More ways to use it — required facts, JSON and Python</strong></summary>

### Check for a missing step

A reply can be correct and still leave out something the customer needs to do. Use `--required` to choose a line from the policy that the answer must cover.

```sh
python main.py --reference "Pickup is free. Bring your order number." --answer "Pickup is free." --required "Bring your order number."
```

The pickup claim gets **SUPPORTED**. The checker also lists **Bring your order number.** under **Missing required**. Repeat `--required` to check more steps. A step missing from the policy itself gives an error so you can correct the input.

### Save results for another program

JSON is a text format that other programs can read. This command saves the seven reports in `results.json`.

```sh
python main.py --examples --json > results.json
```

Direct commands run once and exit. In PowerShell, put prices in single quotes, like `'The fee is $5.'`. Set `NO_COLOR` to `1` for plain text.

### Call the checker from Python

```python
from checker import check_answer

result = check_answer(
    reference="The return window is 7 days.",
    answer="The return window is 30 days.",
)
print(result["claims"][0]["verdict"])  # CONTRADICTED
```

The result includes `overall_verdict`, `claims`, and `missing_required`. An empty answer gives `NO_CLAIMS`. To enter the word `exit` or the number `4` as text in the menu, put it in quotes.

</details>

## 🔷 How it works

The checker uses the same rules every time. [main.py](main.py) reads the inputs, [checker.py](checker.py) checks the claims, and [display.py](display.py) shows the results.

### Project architecture

```mermaid
flowchart TD
    A["Your policy and AI answer"] --> C["main.py reads the input"]
    B["examples.json supplies demo cases"] --> C
    C --> D["checker.py checks each claim"]
    D --> E["Collect verdicts, reasons and evidence"]
    D --> F["Check for missing required steps"]
    E --> G["Build one report"]
    F --> G
    G --> H["display.py shows the results"]
    G --> I["main.py can print JSON"]
```

| Step in the code | What it does |
| --- | --- |
| `extract_claims` | Splits simple sentences. Keeps “approx. 14 days” together so “14 days” cannot become a fact on its own. |
| `normalize` | Treats `$5` and `$5.00` as equal. Keeps words like “only” and “not”. |
| `classify_claim` and `conflict` | Look for a matching rule, a changed amount, or an opposite meaning. If the policy gives two conflicting answers, the checker flags the claim for review. |
| `check_answer` | Puts the results together and checks any required steps. |

**Why check the wording so closely?** A store charges `$12` for a replacement and `$5` for delivery. The answer “The replacement fee is `$5`” uses a real price from the wrong rule. The checker compares the fee name and currency before it compares the numbers.

## 🧪 A mistake the tests caught

The policy said **“Gold members only. Express shipping is free.”** The first version approved “Express shipping is free.” It had separated the benefit from the rule about who could get it.

I shared this case with Codex. We changed the checker to keep a short membership heading with the next sentence. The same answer now gets **UNSUPPORTED** because it leaves out the Gold membership rule.

**The overall result hid the mistakes.** In a harder test with seven claims, the result was `MIXED` both before and after the fixes. The test now checks all seven verdicts in order. It also checks that the reply gets credit for saying “Bring your order number.”

| Test file | What it checks |
| --- | --- |
| [test_adversarial.py](test_adversarial.py) | Tricky answers that drop a restriction, change a price, or remove “not”. |
| [test_checker.py](test_checker.py) | The [seven examples](examples.json), required facts, repeated checks, and menu controls. |
| [test_display.py](test_display.py) | Colors, spacing, narrow screens, and clean JSON output. |

### How I used Codex

I used Codex to plan the work, write code, and run tests. I asked for a menu because typing the full command for every check was slow. I also brought back examples that fooled the checker. We saved them as tests so future changes have to pass them too.

## 🟣 What I would improve next

| Priority | What can go wrong today | What I would add |
| --- | --- | --- |
| **1. Keep rules with every benefit** | A “Gold members only” heading applies to just the next sentence. The checker can miss that the next two benefits also require Gold membership. | Keep the rule active until the next heading. Test a policy with separate Gold and Silver sections. |
| **2. Understand more ways to say the same thing** | “Returns require a receipt” can get `UNSUPPORTED` even when the policy says “A receipt is required for returns.” | Add pairs of sentences that mean the same thing and test small changes that reverse the meaning. |
| **3. Make longer policies easier to use** | The menu takes one line at a time. | Let people open a text file and jump to the exact line behind each verdict. |

For now, use this tool to review short English replies. Check unclear results against the original policy before sending an answer to a customer.
