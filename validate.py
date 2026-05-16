"""出力JSONの整合性チェック"""
import json
from collections import Counter
from pathlib import Path

OUT = Path(__file__).parent / "output"

def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))

def main():
    skills = load("skills.json")
    decos = load("decorations.json")
    armors = load("armors.json")
    weapons = load("weapons.json")

    skill_ids = {s["id"] for s in skills}
    skill_names = {s["name"] for s in skills}

    print(f"== 件数 ==")
    print(f"  skills: {len(skills)} / decorations: {len(decos)}")
    print(f"  armors: {len(armors)} / weapons: {len(weapons)}")

    # 部位分布
    print(f"\n== armors 部位分布 ==")
    for k, v in Counter(a["part"] for a in armors).most_common():
        print(f"  {k}: {v}")

    # 武器種分布
    print(f"\n== weapons 武器種分布 ==")
    for k, v in Counter(w["type"] for w in weapons).most_common():
        print(f"  {k}: {v}")

    # 整合性チェック: armors の skillId が skills.json にあるか
    missing_armor_skills = set()
    for a in armors:
        for sk in a.get("skills", []):
            if sk["skillId"] not in skill_ids:
                missing_armor_skills.add((sk["skillId"], sk["name"]))

    # 武器のスキル整合性
    missing_weapon_skills = set()
    for w in weapons:
        for sk in w.get("skills", []):
            if sk["skillId"] not in skill_ids:
                missing_weapon_skills.add((sk["skillId"], sk["name"]))

    # 装飾品のスキル名整合性（名前ベース）
    missing_deco_skills = set()
    for d in decos:
        if d.get("skill") and d["skill"] not in skill_names:
            missing_deco_skills.add(d["skill"])

    print(f"\n== 整合性 ==")
    print(f"  armors→skills 不整合: {len(missing_armor_skills)}")
    for sid, name in list(missing_armor_skills)[:10]:
        print(f"    - {sid} ({name})")
    print(f"  weapons→skills 不整合: {len(missing_weapon_skills)}")
    for sid, name in list(missing_weapon_skills)[:10]:
        print(f"    - {sid} ({name})")
    print(f"  decorations→skills名 不整合: {len(missing_deco_skills)}")
    for name in list(missing_deco_skills)[:10]:
        print(f"    - {name}")

    # 異常値チェック
    zero_atk = [w["name"] for w in weapons if w.get("atk", 0) == 0]
    zero_def = [a["name"] for a in armors if a.get("defense", 0) == 0]
    print(f"\n== 異常値 ==")
    print(f"  atk=0 武器: {len(zero_atk)} (例: {zero_atk[:5]})")
    print(f"  defense=0 防具: {len(zero_def)} (例: {zero_def[:5]})")

if __name__ == "__main__":
    main()