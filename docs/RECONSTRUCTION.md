# How the reconstruction was made

No drawing and no accepted remains of either building survive. This is one careful reading of the text, not a record of what stood there.

## Three marks

| Mark | Meaning |
|---|---|
| ● Stated | The text gives it |
| ▲ Inferred | It follows from the text, or from arithmetic on it |
| ◇ Conjecture | The text is silent, so something had to be chosen |

## Choices that matter most

| Question | Shown | Other readings |
|---|---|---|
| Length of a cubit | Everything is built in cubits. Metres use 0.445 or 0.525. | 0.444 is implied by the Siloam tunnel inscription. 0.525 is the Egyptian royal cubit. |
| Tabernacle boards | Planks four fingers thick (Josephus). About 165 kg each. | Solid beams a cubit thick (Talmud), about 990 kg each and 47 tonnes in all, for four wagons (Numbers 7:8). Open frames (Cross and others). |
| *Tachash* covering | A grey-blue hide | Dugong, dolphin, badger, or dyed leather. Nobody knows. |
| Shape of the lampstand | Curved branches, set out as in Menahot 28b | Straight branches |
| Cherubim | Robed winged figures | Winged sphinxes, as on Phoenician ivories |
| Temple porch height | 30 cubits | 120 (2 Chronicles 3:4) or 20 (some ancient copies) |
| The Sea, 10 across and 30 round | 10 at the flared lily brim, 30 round the body | A rounded figure |
| Three storeys against the stepped wall | Rooms 5, 6 and 7 wide on ledges of one cubit | None needed: 6+5, 5+6 and 4+7 all make 11 |
| Doorposts "a fifth" and "a fourth" | Both the width and the number of recesses | One or the other |

## What is not shown

- The hundred gold basins (2 Chronicles 4:8)
- The outer court and Solomon's palace
- The hundred loops on each set of curtains, and the tenons under the boards, are described but not modelled one by one

## How sizes are checked

1. Each fact in `src/data` names the part it describes and the size it should have.
2. `npm test` measures the finished vertices of that part and compares.
3. `npm run verify:blender` opens the exported file in Blender and measures again.
4. A copy flipped north to south must fail the orientation tests.

The sculpted figures and simulated cloth are fitted to the same measured parts. `docs/ASSETS.md` lists how closely.
