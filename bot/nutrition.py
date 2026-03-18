ACTIVITY_MULTIPLIERS = {
    "sedentary": 1.2,
    "light": 1.375,
    "moderate": 1.55,
    "active": 1.725,
    "very_active": 1.9,
}

ACTIVITY_LABELS = {
    "sedentary": "Hareketsiz",
    "light": "Az hareketli",
    "moderate": "Orta",
    "active": "Aktif",
    "very_active": "Çok aktif",
}


def calculate_daily_needs(
    gender: str, age: int, height_cm: int, weight_kg: int, activity_level: str
) -> dict:
    if gender == "male":
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
    else:
        bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161

    multiplier = ACTIVITY_MULTIPLIERS.get(activity_level, 1.55)
    calories = round(bmr * multiplier)

    protein = round(weight_kg * 1.3)

    return {"calories": calories, "protein": protein}


def format_household_summary(profiles: list[dict]) -> str:
    if not profiles:
        return "Profil bilgisi yok."

    lines = []
    total_cal = 0
    total_pro = 0

    for p in profiles:
        gender_label = "Erkek" if p["gender"] == "male" else "Kadın"
        activity_label = ACTIVITY_LABELS.get(p["activity_level"], p["activity_level"])
        lines.append(
            f"👤 {p['name']} — {gender_label}, {p['age']} yaş, "
            f"{p['height_cm']}cm, {p['weight_kg']}kg, {activity_label}\n"
            f"   Günlük: {p['daily_calories']} kcal | {p['daily_protein']}g protein"
        )
        total_cal += p["daily_calories"]
        total_pro += p["daily_protein"]

    if len(profiles) > 1:
        lines.append(f"\n📊 Toplam günlük ihtiyaç: {total_cal} kcal | {total_pro}g protein")

    return "\n".join(lines)


def format_nutrition_for_prompt(profiles: list[dict]) -> str:
    if not profiles:
        return ""

    total_cal = sum(p["daily_calories"] for p in profiles)
    total_pro = sum(p["daily_protein"] for p in profiles)
    count = len(profiles)

    parts = [f"Hane halkı bilgileri ({count} kişi):"]
    for p in profiles:
        gender_label = "Erkek" if p["gender"] == "male" else "Kadın"
        activity_label = ACTIVITY_LABELS.get(p["activity_level"], p["activity_level"])
        parts.append(
            f"- {p['name']}: {gender_label}, {p['age']} yaş, "
            f"{p['height_cm']}cm, {p['weight_kg']}kg, {activity_label} "
            f"→ günlük {p['daily_calories']} kcal, {p['daily_protein']}g protein"
        )
    parts.append(f"Toplam günlük ihtiyaç: {total_cal} kcal, {total_pro}g protein")
    parts.append("Bu bilgileri biliyorsun, tekrar sorma. Hesaplamalarda bu verileri kullan.")

    return "\n".join(parts)
