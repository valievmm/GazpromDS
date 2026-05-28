import streamlit as st
import requests
import folium
from streamlit_folium import folium_static

st.set_page_config(page_title="SmartIndustry", layout="wide")
st.title("🏭 Наследие индустрии: умный подбор локации для производства сэндвич-панелей")

API = "http://localhost:8000"

# Инициализация session_state
if "top3" not in st.session_state:
    st.session_state.top3 = []
if "payload" not in st.session_state:
    st.session_state.payload = None
if "report" not in st.session_state:
    st.session_state.report = None
if "selected_region" not in st.session_state:
    st.session_state.selected_region = None

# ===== Форма 10 полей =====
with st.expander("📋 Параметры проекта", expanded=True):
    col1, col2, col3 = st.columns(3)
    with col1:
        volume = st.number_input("Объём выпуска (тыс. м²/год)", 100, 1000, 500, step=50)
        employees = st.number_input("Количество сотрудников", 10, 200, 80, step=10)
        budget = st.slider("Бюджет на участок и подключение (млн руб)", 10, 300, 100, step=10)
    with col2:
        railway = st.checkbox("Необходима ж/д ветка", value=True)
        max_highway = st.slider("Макс. расстояние до трассы (км)", 1, 100, 30)
        arch_priority = st.selectbox("Архитектурный приоритет",
                                     ["Аутентичность региону", "Техно-стиль", "Экодизайн"])
    with col3:
        landscaping = st.multiselect("Благоустройство (до 3)",
                                     ["Аллея", "Сквер с фонтаном", "Беседки", "Сцена",
                                      "Тропа здоровья", "Пруд", "Арт-объект"],
                                     default=["Аллея", "Сквер с фонтаном"],
                                     max_selections=3)
        housing_pct = st.select_slider("Обеспечение жильём сотрудников",
                                       options=[0, 30, 50, 70], value=30) / 100
        housing_type = st.radio("Тип жилья", ["общежитие", "квартиры"], horizontal=True)
        kindergarten = st.selectbox("Мест в детсаду на 100 сотрудников", [0, 15, 30, 50], index=2)
        sports = st.multiselect("Спортобъекты (до 2)",
                                ["Уличные тренажёры", "Стадион", "Бассейн",
                                 "Спортзал", "Хоккейная коробка"],
                                default=["Спортзал"], max_selections=2)

# Сборка payload
payload = {
    "volume": volume,
    "employees": employees,
    "budget": budget,
    "railway": railway,
    "max_highway": max_highway,
    "arch_priority": arch_priority,
    "landscaping": landscaping,
    "housing_pct": housing_pct,
    "housing_type": housing_type,
    "kindergarten_per_100": kindergarten,
    "sports": sports
}

# ===== Шаг 2: Поиск участков =====
if st.button("🔍 Найти участок"):
    with st.spinner("Подбираем лучшие регионы..."):
        resp = requests.post(f"{API}/rank_regions", json=payload)
        if resp.status_code == 200:
            st.session_state.top3 = resp.json()
            st.session_state.payload = payload  # сохраняем параметры
            st.session_state.report = None       # сбрасываем предыдущий отчёт
        else:
            st.error("Ошибка сервера")
            st.session_state.top3 = []

# Отображение результатов, если они есть в session_state
if st.session_state.top3:
    top3 = st.session_state.top3
    st.success(f"Найдено {len(top3)} регионов")

    # Карта
    m = folium.Map(location=[top3[0]["lat"], top3[0]["lon"]], zoom_start=5)
    colors = ["green", "blue", "purple"]
    for i, reg in enumerate(top3):
        folium.Marker(
            [reg["lat"], reg["lon"]],
            popup=f"{i+1}. {reg['name']} (score: {reg['score']})",
            icon=folium.Icon(color=colors[i])
        ).add_to(m)
    st.subheader("📍 ТОП-3 региона на карте")
    folium_static(m, width=1000, height=500)

    # Таблица
    st.subheader("📊 Сравнительная аналитика")
    st.dataframe([{
        "Регион": r["name"],
        "Рейтинг": r["score"],
        "Э/э тариф": r["energy_tariff"],
        "Газ": "✅" if r["gas"] else "❌",
        "Льготы": "✅" if r["tax_incentives"] else "❌",
        "Аренда 1-к кв.": r["avg_rent"],
        "Расст. до стали": r["steel_km"],
        "Стоим. подключ.": f"{r['connection_cost_rub']:,.0f} руб"
    } for r in top3], use_container_width=True)

    # ===== Шаг 3: Аналитическая справка =====
    st.subheader("📑 Полная аналитическая справка")
    # Выбор региона с сохранением в session_state
    region_names = [r["name"] for r in top3]
    selected_region = st.selectbox(
        "Выберите регион для подробного отчёта",
        region_names,
        key="region_selector"  # ключ для сохранения выбора
    )
    st.session_state.selected_region = selected_region

    if st.button("Сформировать справку"):
        if st.session_state.payload is None:
            st.error("Сначала выполните поиск участка.")
        else:
            with st.spinner("Готовим справку и смету..."):
                rep = requests.post(
                    f"{API}/generate_report",
                    json={**st.session_state.payload, "region_name": selected_region}
                )
                if rep.status_code == 200:
                    st.session_state.report = rep.json()
                else:
                    st.error(f"Ошибка сервера: {rep.status_code}")
                    st.session_state.report = None

# ===== Отображение отчёта (если есть) =====
if st.session_state.report:
    rep = st.session_state.report
    if "error" not in rep:
        st.markdown("---")
        st.markdown(f"### 🏘 Социальный паспорт региона **{rep['region']}**")
        st.write(f"- Индекс городской среды: {rep['social']['urban_env_index']}")
        st.write(f"- Обеспеченность детсадами: {rep['social']['kindergartens_per_100']} мест на 100 детей")
        st.write(f"- Профильные колледжи: {rep['social']['colleges']}")
        st.write(f"- Средняя аренда 1-к квартиры: {rep['social']['avg_rent_1room']} руб/мес")

        st.markdown("### 💰 Экономика")
        st.write(f"- Налоговые льготы (ТОР/ОЭЗ): {'Да' if rep['economic']['tax_incentives'] else 'Нет'}")
        st.write(f"- Пониженные страх. взносы: {'Да' if rep['economic']['reduced_insurance'] else 'Нет'}")
        st.write(f"- Энерготариф: {rep['economic']['energy_tariff']} руб/кВт·ч")
        st.write(f"- Средняя зарплата: {rep['economic']['avg_salary']} руб/мес")

        st.markdown("### 🔌 Сетевая инфраструктура")
        st.write(f"- Газ: {'Есть' if rep['networks']['gas_available'] else 'Нет'}")
        st.write(f"- Свободная мощность: {rep['networks']['free_power_kva']} кВА")
        st.write(f"- Стоимость подключения: {rep['networks']['connection_cost_per_kw']} руб/кВт")
        st.write(f"- Оценочная стоимость ТП: {rep['networks']['total_connection_rub']:,.0f} руб")

        st.markdown("### 🚛 Логистика")
        st.write(f"- До поставщика стали: {rep['logistics']['steel_supplier_km']} км")
        st.write(f"- До поставщика утеплителя: {rep['logistics']['insulation_supplier_km']} км")
        st.write(f"- До федеральной трассы: {rep['logistics']['highway_km']} км")
        st.write(f"- Ж/д ветка: {'Есть' if rep['logistics']['railway'] else 'Нет'}")

        st.markdown("### 📐 Расчёт площадей")
        areas = rep["areas"]
        df_areas = {"Объект": list(areas.keys()), "Площадь (м²)": list(areas.values())}
        st.table(df_areas)

        st.markdown("### 🏗 Предварительная смета строительства")
        st.metric("Общая стоимость (млн руб)", f'{rep["cost_million_rub"]} млн ₽')
        st.caption("Включает цех, склад, АБК, дороги, жильё, соцобъекты и благоустройство.")
    else:
        st.error(rep["error"])