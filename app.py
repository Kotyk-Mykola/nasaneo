import streamlit as st
import requests
import pandas as pd
from datetime import datetime, timedelta
import plotly.express as px
import time

# Константи
API_KEY = "DEMO_KEY"
BASE_URL = "https://api.nasa.gov/neo/rest/v1/feed"

def fetch_neo_data(start_date, end_date):
    """
    Отримує дані з NASA API, розбиваючи запити на 7-денні інтервали.
    """
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    
    all_asteroids = []
    current_start = start

    while current_start <= end:
        current_end = current_start + timedelta(days=7)
        if current_end > end:
            current_end = end
            
        str_start = current_start.strftime("%Y-%m-%d")
        str_end = current_end.strftime("%Y-%m-%d")
        
        url = f"{BASE_URL}?start_date={str_start}&end_date={str_end}&api_key={API_KEY}"
        response = requests.get(url)
        
        if response.status_code == 200:
            data = response.json()
            near_earth_objects = data.get("near_earth_objects", {})
            for date_key, asteroids in near_earth_objects.items():
                for ast in asteroids:
                    # Витягуємо та перетворюємо необхідні дані
                    try:
                        diameter_min = ast['estimated_diameter']['meters']['estimated_diameter_min']
                        diameter_max = ast['estimated_diameter']['meters']['estimated_diameter_max']
                        diameter_avg = (diameter_min + diameter_max) / 2.0
                        
                        close_approach = ast['close_approach_data'][0]
                        velocity = float(close_approach['relative_velocity']['kilometers_per_hour'])
                        miss_distance = float(close_approach['miss_distance']['kilometers'])
                        orbiting_body = close_approach['orbiting_body']
                        
                        all_asteroids.append({
                            "name": ast['name'],
                            "date": close_approach['close_approach_date'],
                            "is_hazardous": ast['is_potentially_hazardous_asteroid'],
                            "diameter_min_m": diameter_min,
                            "diameter_max_m": diameter_max,
                            "diameter_avg_m": diameter_avg,
                            "velocity_kmh": velocity,
                            "miss_distance_km": miss_distance,
                            "orbiting_body": orbiting_body
                        })
                    except (KeyError, IndexError, ValueError):
                        continue
        else:
            st.error(f"Помилка API: {response.status_code}. Можливо, перевищено ліміт DEMO_KEY.")
            break
            
        current_start = current_end + timedelta(days=1)
        time.sleep(1) # Затримка, щоб не перевантажити API
        
    return all_asteroids

# --- ІНТЕРФЕЙС STREAMLIT ---

st.set_page_config(page_title="NASA Asteroid Tracker", layout="wide")
st.title("Веб-застосунок для аналізу навколоземних астероїдів")

st.sidebar.header("Налаштування періоду")
period_option = st.sidebar.radio(
    "Оберіть період отримання даних:",
    ("Попередні 7 днів", "Наступні 7 днів", "Власний діапазон дат")
)

today = datetime.today()

if period_option == "Попередні 7 днів":
    start_d = today - timedelta(days=7)
    end_d = today
elif period_option == "Наступні 7 днів":
    start_d = today
    end_d = today + timedelta(days=7)
else:
    start_d = st.sidebar.date_input("Початкова дата", today - timedelta(days=3))
    end_d = st.sidebar.date_input("Кінцева дата", today)

if st.sidebar.button("Завантажити дані"):
    if start_d > end_d:
        st.error("Початкова дата не може бути більшою за кінцеву!")
    else:
        with st.spinner("Отримання даних з NASA NEO API..."):
            raw_data = fetch_neo_data(start_d.strftime("%Y-%m-%d"), end_d.strftime("%Y-%m-%d"))
            
            if raw_data:
                df = pd.DataFrame(raw_data)
                df.to_csv("asteroids.csv", index=False)
                st.success("Дані успішно завантажено та збережено у asteroids.csv!")
                
                st.header("Зведена статистика")
                col1, col2, col3, col4, col5 = st.columns(5)
                
                total_asteroids = df.shape[0]
                hazardous_count = df['is_hazardous'].sum()
                closest_ast = df.loc[df['miss_distance_km'].idxmin()]
                largest_ast = df.loc[df['diameter_avg_m'].idxmax()]
                fastest_ast = df.loc[df['velocity_kmh'].idxmax()]
                
                col1.metric("Загалом астероїдів", total_asteroids)
                col2.metric("Небезпечних", hazardous_count)
                col3.metric("Найближчий (км)", f"{closest_ast['miss_distance_km']:,.0f}", help=closest_ast['name'])
                col4.metric("Найбільший (м)", f"{largest_ast['diameter_avg_m']:.1f}", help=largest_ast['name'])
                col5.metric("Найшвидший (км/год)", f"{fastest_ast['velocity_kmh']:,.0f}", help=fastest_ast['name'])
                
                st.header("Дані у вигляді таблиці")
                st.dataframe(df)
                
                st.header("Графічне подання результатів")
                
                # Графік 1: Кількість астероїдів за днями
                df_counts = df.groupby('date').size().reset_index(name='count')
                fig1 = px.bar(df_counts, x='date', y='count', title="Кількість астероїдів за днями", text_auto=True)
                st.plotly_chart(fig1, use_container_width=True)
                
                col_chart1, col_chart2 = st.columns(2)
                
                # Графік 2: Співвідношення безпечних і небезпечних
                fig2 = px.pie(df, names='is_hazardous', title="Співвідношення небезпечних і безпечних астероїдів",
                              color='is_hazardous', color_discrete_map={True: 'red', False: 'green'})
                col_chart1.plotly_chart(fig2, use_container_width=True)
                
                # Графік 3: Залежність між швидкістю та відстанню
                fig3 = px.scatter(df, x='miss_distance_km', y='velocity_kmh', 
                                  color='is_hazardous', size='diameter_avg_m',
                                  hover_name='name', title="Залежність: Відстань vs Швидкість (розмір точки = діаметр)")
                col_chart2.plotly_chart(fig3, use_container_width=True)
                
            else:
                st.warning("За обраний період даних не знайдено.")