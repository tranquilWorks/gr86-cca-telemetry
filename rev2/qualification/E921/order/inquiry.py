"""Join the two pilot sizes and both repeat schedules without leaking internal prices."""

from pilot import index, population, require, save, O
import sys


def request():
    lots, intake, _ = population()
    keys = index(O / "keys-HOLD.csv", "mpn")
    indices = index(O / "indices-20261227.csv", "mpn")
    options = [
        index(O / (name + "-HOLD.csv"), "mpn")
        for name in ("pilot2", "pilot5", "lot25", "pooled", "stored")
    ]
    require(
        all(x.keys() == lots.keys() for x in options)
        and keys.keys() <= lots.keys()
        and indices.keys() <= lots.keys(),
        "unmapped request",
    )
    for m, p in lots.items():
        a = intake[m]
        count = int(p["per_start"])
        row = dict(
            manufacturer=p["maker"],
            MPN=m,
            refs=p["refs"],
            process=p["assembly"],
            lookup_only=a["public_lookup"],
            per_board=count,
        )
        refset = p["refs"].split()
        require(len(refset) == count == len(set(refset)), "duplicate placement")
        for q, tab in zip((2, 5, 25, 25, 25), options, strict=True):
            case = tab[m]
            require(
                case["code"] == row["lookup_only"]
                and sorted(case["refs"].split()) == sorted(refset)
                and int(case["net_per_start"]) == count * q
                and int(case["assembly_each"])
                == max(
                    count * q + int(case["loss_per_start"]), int(case["min_per_start"])
                ),
                "setup quantity " + m,
            )
        two, five, one, pool, keep = [tab[m] for tab in options]
        require(
            int(pool["required"]) == 2 * int(one["required"])
            and int(keep["required"]) == int(pool["required"]) + int(keep["reserve"]),
            "pooled " + m,
        )
        for name, value in [
            ("pilot_2", two),
            ("pilot_5", five),
            ("each_25", one),
            ("both_25", pool),
        ]:
            row[name + "_fit"] = (
                count * {"pilot_2": 2, "pilot_5": 5, "each_25": 25, "both_25": 50}[name]
            )
            row[name + "_setup_model"] = int(value["required"])
        lead = keys.get(m, {})
        direct = indices.get(m, {})
        task = a["issue"]
        if task.startswith(
            ("check inventory", "refresh inventory", "confirm second lot")
        ):
            task = "confirm exact inventory and preorder for both starts"
            if int(one["short_of_setup"]):
                task = "resolve first and second starts including exact Global"
            elif int(keep["short_of_preorder"]) or lead:
                task = "confirm both starts and exact Global fallback"
        channel = lead.get("channel", "DigiKey" if direct else "MPN")
        key = lead.get("key") or direct.get("search_key") or m
        require((key == m) == (channel == "MPN"), "unattributed lookup " + m)
        row.update(
            model_storage_extra=int(keep["reserve"]),
            model_preorder_min=int(one["preorder_floor"]),
            search_source=channel,
            Global_search_only=key,
            resolve=task,
            status="UNSENT HOLD",
        )
        yield row


if __name__ == "__main__":
    require(sys.argv[1:] in ([], ["--write"]), "optional --write")
    rows = sorted(request(), key=lambda r: (r["MPN"], r["refs"]))
    require(
        len(rows) == 217 and sum(int(r["per_board"]) for r in rows) == 450,
        "BOM coverage",
    )
    for name, qty in [("pilot_2", 2), ("pilot_5", 5), ("each_25", 25), ("both_25", 50)]:
        require(sum(r[name + "_fit"] for r in rows) == 450 * qty, "fitted count")
    save("inquiry-HOLD.csv", rows, bool(sys.argv[1:]))
    print(
        "Unsent. 217 exact MPNs. Factory placements 900, 2250, 11250 per start, 22500 across both."
    )
