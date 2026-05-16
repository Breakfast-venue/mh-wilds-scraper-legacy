"""全スクレイパーを実行して output/*.json を吐く"""
from scrapers import skills, decorations, armors, weapons
from scrapers._common import save_json


def main() -> None:
    print("== skills ==")
    save_json("skills.json", skills.scrape())

    print("== decorations ==")
    save_json("decorations.json", decorations.scrape())

    print("== armors ==")
    save_json("armors.json", armors.scrape())

    print("== weapons ==")
    save_json("weapons.json", weapons.scrape())

    print("done!")


if __name__ == "__main__":
    main()