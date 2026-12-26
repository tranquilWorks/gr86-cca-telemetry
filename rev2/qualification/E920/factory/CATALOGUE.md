# Factory intake and cost screen · 26 December 2026 UTC

**Both lots on HOLD.** The public catalogue now has a lookup for every factory line. No stock is allocated. The two quantity columns in the [intake plan](intake-20261226-HOLD.csv) belong to separate dates with 25 boards each. Only U401 is owner-fitted. Send nothing without separate authorization.

### What changed

The [December 17 authenticated offers](../../../reviews/B3-E9/3e4f6ba/jlc/offers/README.md) and the [historical comparison](routes-HOLD.csv) remain the reference for actual dated terms. They precede changes to population and quantity. They do not reserve today's material. The [new observation](public-20261226-HOLD.csv) supplements the engineering ledger without filling the nine unaccepted CAD fields, changing MPNs or overwriting the approved route history. Index searches including the December 22 [JLC Parts index](https://yaqwsx.github.io/jlcparts/) supplied search keys. Each observation was then extracted from the linked **JLCPCB detail page**. Each record gives its page SHA-256, label, process, flags and displayed price intervals. Cached HTML stays outside the package. A later page may differ.

| Previously blank | Public key | Previously blank | Public key |
|---|---|---|---|
| R812 | [C4343501](https://jlcpcb.com/partdetail/C4343501) | C1409 | [C2180026](https://jlcpcb.com/partdetail/C2180026) |
| U406 | [C545925](https://jlcpcb.com/partdetail/C545925) | R159 | [C2080712](https://jlcpcb.com/partdetail/C2080712) |
| R166 | [C1694494](https://jlcpcb.com/partdetail/C1694494) | R167 | [C2088589](https://jlcpcb.com/partdetail/C2088589) |
| R829 | [C2079079](https://jlcpcb.com/partdetail/C2079079) | R830 | [C2079053](https://jlcpcb.com/partdetail/C2079053) |
| R1401 | [C2601956](https://jlcpcb.com/partdetail/C2601956) | — | — |

### Decisions in order

1. **L121** is blocked. [C1331247](https://jlcpcb.com/partdetail/WurthElektronik-7443551221/C1331247) reports disabled buying and a discontinued-product reason despite a visible 162-piece preorder field. Count zero committed. Resolve with dated [Würth lifecycle and application evidence](https://www.we-online.com/en/components/products/WE-HCI) for 7443551221 and accepted JLC Global intake using [732-2183-1-ND or -6-ND](https://www.digikey.co.uk/en/products/detail/w%C3%BCrth-elektronik/7443551221/2175599), or documented correction and approved exact JLC supply. Include hot inductance, end-use approval and process terms in the evidence package.
2. **D122** [C7507867](https://jlcpcb.com/partdetail/C7507867) shows BZT52H-A24-QX, hint 84 and preorder minimum 13. Confirm both builds, the A grade, QX reel, GJ mark, orientation, SOD123F and accepted factory mounting. Hold if packaging, polarity or hot qualification differs.
3. **Factory placement** needs exceptions resolved. [C177](https://jlcpcb.com/partdetail/C17323569), [F1101](https://jlcpcb.com/partdetail/C3163938) and [D101](https://jlcpcb.com/partdetail/C7310058) show `manualWeld` despite the SMT plan. Require automated factory SMT acceptance on the exact package or accepted Global tape with that same process. Keep the original 52 secondary joints. [C308912](https://jlcpcb.com/partdetail/C308912) has a blank brand marker at C1404/C1405. Require traceability to KYOCERA AVX [TCJB476M010R0070](https://www.lcsc.com/product-detail/C308912.html). The only permitted part-number normalization drops one leading zero for the four Molex 043045 references by part number. Check all seven sites and plating against the original drawing.
4. **Balances** need new receipts for all 217 MPNs. The visible `canPresaleNumber` field is zero on 61 lines, below the first trial quantity on 76 and below the pooled trial quantity on 79. These are overlapping search priorities. For example [R503](https://jlcpcb.com/partdetail/C861352) shows zero and a minimum of 403. Ask for an exact Global comparison using the intake plan. Verify all catalogue identities again against the [manufacturer and process review](INTAKE.md). No consignment, direct distributor order, substitute or extra hand operation.

5. **R816** now uses [C4088877](https://jlcpcb.com/partdetail/C4088877) at $0.6062 for the net 25. The minimum is 15 and the public presale counter reads zero. Seek verified supply, exact tape and [extended TCR evidence](INTAKE.md) including R133 and R814. C2088702 is a rejected predecessor.

### Budget sensitivity in US dollars

| Public price experiment | Pieces | Parts total | Per board |
|---|---:|---:|---:|
| Net 25 | 11,250 | 5,622.78 | 224.91 |
| Net 50 pooled | 22,500 | 10,417.50 | 208.35 |
| One setup with quantity pressure | 91,893 | 6,416.68 | 256.67 |
| Two setups with shared purchase and quantity pressure | 97,967 | 11,039.45 | 220.79 |
| Hypothetical cheapest displayed tier for every MPN at net 25 | 11,250 | 3,693.49 | 147.74 |

The four revised public lines have zero visible presale balance. At net quantity per 25 boards, [C4047073](https://jlcpcb.com/partdetail/C4047073) has a displayed minimum of 4 and unit price of $2.8397, [C2601957](https://jlcpcb.com/partdetail/C2601957) 7 and $1.4901, [C7293491](https://jlcpcb.com/partdetail/C7293491) 3 and $3.4263, and [C3946734](https://jlcpcb.com/partdetail/C3946734) 13 and $0.7304. Verify the large quantity break on C2601957 with JLC before relying on pooled pricing. See the [reel and placement checks](INTAKE.md).

Use the interval containing each quantity. Round independent USD totals to cents, nearest with ties upward. Eleven headline prices differ from their first tier. The pressure cases use the maximum of prior applicable purchase floors, the displayed preorder minimum and one or two independent setup needs. Each setup takes the larger of the two visible placement floors and net plus the larger loss. This tests sensitivity to high published minima without assuming full reels or spare transfers. Only authenticated terms can establish pack rounding, allocation, storage loss or actual pricing.

The two largest lines, [C2482678](https://jlcpcb.com/partdetail/C2482678) and [C688371](https://jlcpcb.com/partdetail/C688371), contribute $33.28 per board at 25. Even applying each most favorable tier to 25 boards regardless of minimums leaves only $2.26 below $150 before bare PCB, assembly, loss, fixtures, freight, taxes, U401 or test. This is a cost warning. It supplies no binding lower bound on negotiated pricing. Compare authenticated separate and pooled landed quotes before spending money.

### Reproduction and supplier evidence

Run `python3 -B factory/catalogue.py` from E920. It compares all 217 records, regenerates the plan and blank form in memory and tests 35 rejection cases including lookalike parts, exception flags, stale terms, short allocation, duplicate IDs and changed receipts. With the original snapshot, add `--pages DIRECTORY` for byte comparison from files named `short-C<number>.html`. A refresh belongs in a separate dated review.

For later authenticated terms make an external copy of [the response form](response-20261226-HOLD.csv) per scenario. Follow the [intake requirements](README.md). Keep the public key as the candidate code. For Global record the accepted supply SKU separately. Require `CONFIRMED` for `buy_status_resolved` on L121, `OEM_trace` on C1404/C1405 and `automated_SMT` on the three mismatches only. Leave each inapplicable exception field empty. Supply evidence files named by their lowercase SHA-256 with no extension. Run `python3 -B factory/catalogue.py --quote FILE --evidence DIRECTORY`. Inspect each original for authority, applicability, actual dates, allocation and fees. The program checks integrity, flags and arithmetic only. No result authorizes buying or manufacturing.
