"""File-level sources for the openly licensed replacement portraits."""

from pathlib import Path


PORTRAITS = {
    "asake": ("asake.png", "Mensah Memories", "Asake_in_2024_performing_at_a_Toronto_concert.png", "CC BY 3.0", "licenses/by/3.0"),
    "ayra-starr": ("ayra-starr.jpg", "Capital FM Kenya", "Ayra_Starr_performing_at_Shoke_Shoke_Festival_2023.jpg", "CC BY 3.0", "licenses/by/3.0"),
    "rema": ("rema.png", "Thealfe Studios", "Rema_at_2019_LFW.png", "CC BY-SA 4.0", "licenses/by-sa/4.0"),
    "aya-nakamura": ("aya-nakamura.jpg", "Aya Nakamura", "Aya_Nakamura_2023.jpg", "CC BY-SA 4.0", "licenses/by-sa/4.0"),
    "gims": ("gims.jpg", "Aman ADO", "MAITRE_GIMS_2.jpg", "CC0 1.0", "publicdomain/zero/1.0"),
    "tyla": ("tyla.jpg", "Janeirohy", "Tyla_at_2026_Montreux_Jazz_Festival_2_%28cropped%29.jpg", "CC BY-SA 4.0", "licenses/by-sa/4.0"),
}


def replacement_portrait(stem):
    filename, author, source, licence, licence_path = PORTRAITS[stem]
    path = Path(__file__).resolve().parent / "assets" / "licensed-source" / filename
    credit = (
        f"[{author}](https://commons.wikimedia.org/wiki/File:{source}) · "
        f"[{licence}](https://creativecommons.org/{licence_path}/)"
    )
    return path, credit
