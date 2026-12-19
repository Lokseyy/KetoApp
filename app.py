import random
import requests
import streamlit as st

st.set_page_config(
    page_title="Keto Family Planner",
    page_icon="🥩",
    layout="centered",
)

# Pull API key securely from Streamlit Secrets (falls back to input box if testing locally)
if "SPOONACULAR_API_KEY" in st.secrets:
  API_KEY = st.secrets["SPOONACULAR_API_KEY"]
else:
  API_KEY = st.sidebar.text_input("Spoonacular API Key", type="password")

# Built with join() so the exact API endpoint URL is preserved
BASE_URL = "".join(
    ["https://", "api.", "spoonacular.com", "/recipes/complexSearch"]
)

DINNER_CARB_SIDES = [
    "90-second microwave Jasmine or Basmati rice",
    "Boiled pasta tossed with butter and parmesan",
    "Baked potatoes or microwave sweet potatoes",
    "Garlic bread or warm dinner rolls",
    "Steamed corn on the cob or peas",
    "Roasted baby potatoes",
    "Macaroni and cheese",
]


def get_calories(recipe):
  """Extracts calories per serving from Spoonacular nutrition data."""
  nutrients = recipe.get("nutrition", {}).get("nutrients", [])
  for n in nutrients:
    if n.get("name") == "Calories":
      return round(n.get("amount", 0))
  return 0


def fetch_popular_keto_recipes(meal_type, min_cal, max_cal, count=20):
  """Fetches popular keto recipes within a specific calorie range."""
  params = {
      "apiKey": API_KEY,
      "diet": "ketogenic",
      "type": meal_type,
      "sort": "popularity",
      "number": count,
      "minCalories": min_cal,
      "maxCalories": max_cal,
      "addRecipeInformation": True,
      "addRecipeNutrition": True,
      "fillIngredients": True,
      "excludeIngredients": "cauliflower",
  }

  response = requests.get(BASE_URL, params=params, timeout=15)
  response.raise_for_status()

  if not response.text.strip():
    raise ValueError(
        f"Empty response from Spoonacular (HTTP {response.status_code})."
    )

  return response.json().get("results", [])


def build_weekly_plan():
  """Fetches recipes, balances daily calories near 1,800 kcal, and aggregates groceries."""
  breakfasts = fetch_popular_keto_recipes(
      "breakfast", min_cal=350, max_cal=550, count=20
  )
  lunches = fetch_popular_keto_recipes(
      "salad,soup,lunch", min_cal=450, max_cal=650, count=20
  )
  dinners = fetch_popular_keto_recipes(
      "main course", min_cal=650, max_cal=950, count=25
  )

  if len(breakfasts) < 2 or len(lunches) < 3 or len(dinners) < 7:
    raise ValueError(
        "Not enough recipes returned. Check your API key or daily quota."
    )

  prep_breakfasts = random.sample(breakfasts, 2)
  prep_lunches = random.sample(lunches, 3)

  days = [
      "Monday",
      "Tuesday",
      "Wednesday",
      "Thursday",
      "Friday",
      "Saturday",
      "Sunday",
  ]
  available_dinners = dinners.copy()
  selected_dinners = []

  # Match dinners to bring each day as close to 1,800 kcal as possible
  for i in range(7):
    b_cal = get_calories(prep_breakfasts[i % 2])
    l_cal = get_calories(prep_lunches[i % 3])
    needed_d_cal = 1800 - (b_cal + l_cal)

    available_dinners.sort(key=lambda d: abs(get_calories(d) - needed_d_cal))
    top_matches = available_dinners[: min(3, len(available_dinners))]
    chosen_dinner = random.choice(top_matches)

    selected_dinners.append(chosen_dinner)
    available_dinners.remove(chosen_dinner)

  schedule = []
  shopping_list = {}

  for i, day in enumerate(days):
    b_meal = prep_breakfasts[i % 2]
    l_meal = prep_lunches[i % 3]
    d_meal = selected_dinners[i]

    b_cal = get_calories(b_meal)
    l_cal = get_calories(l_meal)
    d_cal = get_calories(d_meal)

    schedule.append({
        "day": day,
        "total_cal": b_cal + l_cal + d_cal,
        "b_option": (i % 2) + 1,
        "b_meal": b_meal,
        "b_cal": b_cal,
        "l_option": (i % 3) + 1,
        "l_meal": l_meal,
        "l_cal": l_cal,
        "d_meal": d_meal,
        "d_cal": d_cal,
        "carb_side": random.choice(DINNER_CARB_SIDES),
    })

    # Aggregate ingredients for all 3 meals eaten on this day
    for meal in (b_meal, l_meal, d_meal):
      for ing in meal.get("extendedIngredients", []):
        name = (
            (ing.get("nameClean") or ing.get("name", "Unknown Item"))
            .lower()
            .strip()
        )
        amount = ing.get("measures", {}).get("us", {}).get("amount", 0)
        unit = ing.get("measures", {}).get("us", {}).get("unitShort", "").lower()

        key = (name, unit)
        shopping_list[key] = shopping_list.get(key, 0) + amount

  # Format sorted shopping list strings
  formatted_groceries = []
  for (name, unit), total_amount in sorted(shopping_list.items()):
    formatted_amt = (
        round(total_amount, 2) if total_amount % 1 != 0 else int(total_amount)
    )
    unit_str = f" {unit}" if unit else ""
    formatted_groceries.append(f"{formatted_amt}{unit_str} {name.title()}")

  return {
      "prep_breakfasts": prep_breakfasts,
      "prep_lunches": prep_lunches,
      "schedule": schedule,
      "groceries": formatted_groceries,
  }


# --- MOBILE UI LAYOUT ---
st.title("🥩 Keto Meal Prep & Family Planner")
st.caption("Target: ~1,800 kcal/day • 2 Breakfasts • 3 Lunches • 7 Dinners")

if not API_KEY:
  st.warning(
      "Please add your `SPOONACULAR_API_KEY` in Streamlit Secrets (or the"
      " sidebar) to begin."
  )
  st.stop()

if st.button(
    "🔄 Generate New Weekly Plan", type="primary", use_container_width=True
):
  with st.spinner("Fetching recipes & balancing ~1,800 kcal/day..."):
    try:
      st.session_state["meal_plan"] = build_weekly_plan()
    except Exception as e:
      st.error(f"Error generating plan: {e}")

if "meal_plan" in st.session_state:
  plan = st.session_state["meal_plan"]

  tab_prep, tab_days, tab_shop = st.tabs(
      ["🍳 Meal Prep", "📅 Daily Plan", "🛒 Groceries"]
  )

  # TAB 1: MEAL PREP SUMMARY
  with tab_prep:
    st.subheader("Breakfast Prep (2 Options)")
    for idx, b_meal in enumerate(plan["prep_breakfasts"], 1):
      days_count = 4 if idx == 1 else 3
      cal = get_calories(b_meal)
      url = b_meal.get("sourceUrl", "#")
      st.markdown(
          f"**Option {idx} ({days_count} days):** [{b_meal['title']}]({url})"
          f" — *~{cal} kcal*"
      )

    st.divider()
    st.subheader("Lunch Prep (3 Options)")
    for idx, l_meal in enumerate(plan["prep_lunches"], 1):
      days_count = 3 if idx == 1 else 2
      cal = get_calories(l_meal)
      url = l_meal.get("sourceUrl", "#")
      st.markdown(
          f"**Option {idx} ({days_count} days):** [{l_meal['title']}]({url})"
          f" — *~{cal} kcal*"
      )

  # TAB 2: DAILY SCHEDULE
  with tab_days:
    for entry in plan["schedule"]:
      with st.container(border=True):
        st.markdown(f"### {entry['day']} (~{entry['total_cal']} kcal)")

        b_url = entry["b_meal"].get("sourceUrl", "#")
        l_url = entry["l_meal"].get("sourceUrl", "#")
        d_url = entry["d_meal"].get("sourceUrl", "#")

        st.markdown(
            f"**Breakfast (Opt {entry['b_option']}):**"
            f" [{entry['b_meal']['title']}]({b_url}) *({entry['b_cal']} kcal)*"
        )
        st.markdown(
            f"**Lunch (Opt {entry['l_option']}):**"
            f" [{entry['l_meal']['title']}]({l_url}) *({entry['l_cal']} kcal)*"
        )
        st.markdown(
            f"**Dinner:** [{entry['d_meal']['title']}]({d_url})"
            f" *({entry['d_cal']} kcal)*"
        )
        st.info(f"🍚 **Family Dinner Carb Side:** {entry['carb_side']}")

  # TAB 3: INTERACTIVE GROCERY LIST
  with tab_shop:
    st.subheader("Weekly Shopping List")
    st.caption("Tap items as you shop (scaled for 7 days):")
    for idx, item in enumerate(plan["groceries"]):
      st.checkbox(item, key=f"grocery_{idx}")
