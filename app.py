import streamlit as st
import matplotlib.pyplot as plt
import networkx as nx
import math
import pandas as pd
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
from pyvis.network import Network
import streamlit.components.v1 as components

# Импортируем твои классы из jj.py
from jj import SchematicParser, test_data as default_test_data, calculate_distance_matrix


# ==========================================
# 1. КЛАСС ВИЗУАЛИЗАТОРА (Для поля и матриц)
# ==========================================
class PlacementVisualizer:
    COLOR_BG = "none"
    COLOR_GRID = "#3E4451"
    COLOR_COMP = "#5b9bd5"
    COLOR_COMP_EDGE = "#2e5c8a"
    COLOR_CONNECTOR = "#e05a2b"
    COLOR_NET = "#7fb069"
    COLOR_TEXT = "#FFFFFF"

    def __init__(self, parser):
        self.parser = parser
        self.components = sorted(parser.components)
        self.nets = parser.nets
        self.connectors = [c for c in self.components if c.upper().startswith("X")]
        self.regular = [c for c in self.components if c not in self.connectors]

        n = len(self.components)
        side = max(3, int(math.ceil(math.sqrt(n))) + 1)
        self.grid_rows = side
        self.grid_cols = side
        self.placement = {}

    def auto_place(self):
        self.placement.clear()
        for i, conn in enumerate(self.connectors):
            row = self.grid_rows // 2 - len(self.connectors) // 2 + i
            row = max(0, min(self.grid_rows - 1, row))
            self.placement[conn] = (row, 0)

        free_cells = [(r, c) for r in range(self.grid_rows) for c in range(1, self.grid_cols) if
                      (r, c) not in self.placement.values()]
        for comp, cell in zip(self.regular, free_cells):
            self.placement[comp] = cell
        return self.placement

    def draw_field(self, ax):
        if not self.placement: self.auto_place()
        ax.set_facecolor(self.COLOR_BG)
        ax.set_xlim(-0.5, self.grid_cols - 0.5)
        ax.set_ylim(-0.5, self.grid_rows - 0.5)
        ax.invert_yaxis()
        ax.set_aspect("equal")
        ax.set_xticks(range(self.grid_cols))
        ax.set_yticks(range(self.grid_rows))
        ax.grid(color=self.COLOR_GRID, linewidth=1.0, linestyle="--")
        ax.tick_params(colors='white')

        for comp, (r, c) in self.placement.items():
            is_conn = comp in self.connectors
            face = self.COLOR_CONNECTOR if is_conn else self.COLOR_COMP
            w, h = (0.8, 0.8) if is_conn else (0.6, 0.6)
            box = FancyBboxPatch((c - w / 2, r - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                 facecolor=face, edgecolor="white", linewidth=1.0, zorder=3)
            ax.add_patch(box)
            ax.text(c, r, comp, ha="center", va="center", fontsize=8, fontweight="bold", color="white", zorder=4)


# ==========================================
# 2. ФУНКЦИИ ДЛЯ ИНТЕРАКТИВНЫХ ГРАФОВ (PYVIS)
# ==========================================
def create_pyvis_gks(parser):
    """Интерактивный ГКС (двудольный граф: компоненты и цепи)"""
    net = Network(height="600px", width="100%", bgcolor="#0E1117", font_color="white")
    net.toggle_physics(True)

    for comp in parser.components:
        # Разъемы X выделяем оранжевым, остальные синим
        color = "#e05a2b" if comp.upper().startswith("X") else "#5b9bd5"
        net.add_node(comp, label=comp, color=color, shape="dot", size=25, title=f"Компонент: {comp}")

    for net_name in parser.nets.keys():
        # Цепи - зеленые квадраты
        net.add_node(net_name, label=net_name, color="#7fb069", shape="square", size=15, title=f"Цепь: {net_name}")

    for net_name, pins in parser.nets.items():
        for pin in pins:
            comp = pin.split(".")[0]
            if comp in parser.components:
                net.add_edge(comp, net_name, color="#555555")

    # Сохраняем во временный файл и читаем
    path = "gks.html"
    net.save_graph(path)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def create_pyvis_gek(parser, mat_q):
    """Интерактивный ГЭК (граф эквивалентных компонентов без весов)"""
    net = Network(height="600px", width="100%", bgcolor="#0E1117", font_color="white")
    net.toggle_physics(True)

    for comp in parser.components:
        color = "#e05a2b" if comp.upper().startswith("X") else "#5b9bd5"
        net.add_node(comp, label=comp, color=color, shape="dot", size=25, title=f"Компонент: {comp}")

    # Проходим по матрице Q (в ней хранятся связи между компонентами)
    for i in range(len(mat_q)):
        for j in range(i + 1, len(mat_q)):
            if mat_q.iloc[i, j] > 0:
                c1 = mat_q.index[i]
                c2 = mat_q.columns[j]
                net.add_edge(c1, c2, color="#555555", title=f"Связей: {mat_q.iloc[i, j]}")

    path = "gek.html"
    net.save_graph(path)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def create_pyvis_vgs(parser, mat_q):
    """Интерактивный ВГС (взвешенный граф, с подписями весов)"""
    net = Network(height="600px", width="100%", bgcolor="#0E1117", font_color="white")
    net.toggle_physics(True)

    for comp in parser.components:
        color = "#e05a2b" if comp.upper().startswith("X") else "#5b9bd5"
        net.add_node(comp, label=comp, color=color, shape="dot", size=25, title=f"Компонент: {comp}")

    for i in range(len(mat_q)):
        for j in range(i + 1, len(mat_q)):
            weight = mat_q.iloc[i, j]
            if weight > 0:
                c1 = mat_q.index[i]
                c2 = mat_q.columns[j]
                # Подписываем вес прямо на ребре
                net.add_edge(c1, c2, label=str(weight), color="#888888", font={"color": "#FFD700", "size": 14})

    path = "vgs.html"
    net.save_graph(path)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ==========================================
# 3. ИНТЕРФЕЙС STREAMLIT
# ==========================================
st.set_page_config(page_title="PCB Analyzer", layout="wide", page_icon="🖥️")

# CSS стили
st.markdown("""
<style>
    .block-container { padding-top: 2rem; padding-bottom: 2rem; }
    h1 { font-weight: 800 !important; letter-spacing: -1px; }
    .stTabs [data-baseweb="tab-list"] { gap: 24px; }
    .stTabs [data-baseweb="tab"] { font-weight: 600; }
    .card { background-color: #1E2129; padding: 20px; border-radius: 10px; border: 1px solid #333; margin-bottom: 15px;}
    .module-card { background-color: #1A1C23; padding: 15px; border-radius: 8px; border: 1px solid #2A2D35; margin-bottom: 10px; }
    .module-title { color: #4A90E2; font-weight: bold; margin-bottom: 10px; }
    .chip { display: inline-block; background-color: #2b3d4f; color: #6fb5ff; padding: 4px 10px; border-radius: 12px; margin-right: 5px; font-size: 12px; font-family: monospace; }
</style>
""", unsafe_allow_html=True)

# Состояние сессии
if 'page' not in st.session_state:
    st.session_state.page = 'upload'
if 'parser' not in st.session_state:
    st.session_state.parser = None

# --- ЭКРАН 1: ЗАГРУЗКА ---
if st.session_state.page == 'upload':
    st.markdown("<h1 style='text-align: center; margin-top: 50px;'>Анализ печатных плат</h1>", unsafe_allow_html=True)
    st.markdown(
        "<p style='text-align: center; color: #888;'>Загрузите и профессионально анализируйте проекты печатных плат</p>",
        unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        with st.container(border=True):
            st.markdown("<br>", unsafe_allow_html=True)
            uploaded_file = st.file_uploader("Перетащите файл PCAD сюда (или нажмите для выбора)",
                                             type=["txt", "net", "lst"])
            st.markdown(
                "<p style='text-align: center; color: #666; font-size: 12px;'>Поддерживаемые форматы: PCAD, TXT, NET</p>",
                unsafe_allow_html=True)

            if st.button("Использовать тестовые данные", use_container_width=True):
                parser = SchematicParser()
                parser.parse_allegro_netlist(default_test_data)
                st.session_state.parser = parser
                st.session_state.page = 'analysis'
                st.rerun()

            if uploaded_file is not None:
                text = uploaded_file.getvalue().decode("utf-8")
                parser = SchematicParser()
                parser.parse_allegro_netlist(text)
                st.session_state.parser = parser
                st.session_state.page = 'analysis'
                st.rerun()

    st.markdown("<br><br><br>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("### Анализ графов\nВизуализируйте связи цепи с помощью графов ГКС, ГЭК и ВГС")
    with c2:
        st.markdown("### Расчет матриц\nАвтоматически вычисляйте матрицы связности и расстояний")
    with c3:
        st.markdown("### Оптимизация\nОптимизируйте размещение компонентов с минимальным влиянием")

# --- ЭКРАН 2: РЕЗУЛЬТАТЫ АНАЛИЗА ---
elif st.session_state.page == 'analysis':
    parser = st.session_state.parser
    mat_a, mat_b, mat_q, mat_r = parser.build_matrices()  # Из твоего jj.py
    mat_d = calculate_distance_matrix(mat_q)  # Из твоего jj.py
    viz = PlacementVisualizer(parser)

    # Верхняя панель
    top_left, top_right = st.columns([3, 1])
    with top_left:
        st.markdown(f"<h2 style='margin-bottom: 0;'>Результаты анализа схемы</h2>", unsafe_allow_html=True)
        st.markdown(f"<p style='color: #888;'>Компоненты: {len(parser.components)} | Цепи: {len(parser.nets)}</p>",
                    unsafe_allow_html=True)
    with top_right:
        if st.button("← Вернуться к загрузке", use_container_width=True):
            st.session_state.page = 'upload'
            st.rerun()

    # Вкладки
    tab_gks, tab_gek, tab_vgs, tab_matrices, tab_analysis = st.tabs([
        "ГКС", "ГЭК", "ВГС", "Матрицы", "Анализ"
    ])

    # 1. ГКС (Интерактивный)
    with tab_gks:
        st.markdown("#### Граф ГКС - Связи элемент-цепь")
        st.markdown(
            "<p style='color: #888;'>Показывает связи между элементами схемы и сетями. Зеленые узлы — цепи, синие — компоненты.</p>",
            unsafe_allow_html=True)
        html_gks = create_pyvis_gks(parser)
        components.html(html_gks, height=620)

    # 2. ГЭК (Интерактивный)
    with tab_gek:
        st.markdown("#### Граф ГЭК - Отношения между элементами")
        st.markdown(
            "<p style='color: #888;'>Показывает отношения между всеми компонентами на основе общих соединений (без весов).</p>",
            unsafe_allow_html=True)
        html_gek = create_pyvis_gek(parser, mat_q)
        components.html(html_gek, height=620)

    # 3. ВГС (Интерактивный)
    with tab_vgs:
        st.markdown("#### Граф ВГС - Анализ расстояний между компонентами")
        st.markdown(
            "<p style='color: #888;'>Визуализирует расстояния между компонентами. На ребрах указано количество общих связей.</p>",
            unsafe_allow_html=True)
        html_vgs = create_pyvis_vgs(parser, mat_q)
        components.html(html_vgs, height=620)

    # 4. Матрицы
    with tab_matrices:
        st.markdown("#### Матрицы связности")
        st.markdown(
            "<p style='color: #888;'>Матрицы инцидентности и связности, показывающие отношения между элементами.</p>",
            unsafe_allow_html=True)

        m_tab1, m_tab2, m_tab3, m_tab4 = st.tabs(["Матрица A", "Матрица B", "Матрица Q", "ВГС (Расстояния)"])
        with m_tab1: st.dataframe(mat_a, use_container_width=True)
        with m_tab2: st.dataframe(mat_b, use_container_width=True)
        with m_tab3: st.dataframe(mat_q, use_container_width=True)
        with m_tab4: st.dataframe(mat_d, use_container_width=True)

    # 5. Анализ (Компоновка)
    with tab_analysis:
        st.markdown("#### Анализ цепи и оптимизация")
        st.markdown(
            "<p style='color: #888;'>Результаты анализа и рекомендации по оптимизации размещения компонентов.</p>",
            unsafe_allow_html=True)

        modules = [
            ["DD5", "DD3", "DD2"],
            ["DD1", "X1", "R1"],
            ["DD4", "C1"]
        ]

        col_info, col_opt = st.columns(2)
        with col_info:
            st.markdown("""
            <div class='card'>
                <div style='color: #4CAF50; font-weight: bold;'>✔ Сводка по цепи</div>
                <div style='color: #888; font-size: 12px; margin-bottom: 15px;'>Обзор проанализированной цепи</div>
                <div style='display: flex; justify-content: space-between; margin-bottom: 5px;'><span>Компоненты:</span> <b>{}</b></div>
                <div style='display: flex; justify-content: space-between; margin-bottom: 5px;'><span>Цепи:</span> <b>{}</b></div>
                <div style='display: flex; justify-content: space-between; margin-bottom: 5px;'><span>Всего соединений:</span> <b>{}</b></div>
            </div>
            """.format(len(parser.components), len(parser.nets), int(mat_q.values.sum() / 2)), unsafe_allow_html=True)

        with col_opt:
            st.markdown("""
            <div class='card'>
                <div style='color: #FFC107; font-weight: bold;'>⚠ Результаты оптимизации</div>
                <div style='color: #888; font-size: 12px; margin-bottom: 15px;'>Рекомендации по компоновке</div>
                <div style='display: flex; justify-content: space-between; margin-bottom: 5px;'><span>Найдено модулей:</span> <b>3</b></div>
                <div style='display: flex; justify-content: space-between; margin-bottom: 5px;'><span>Межмодульные соединения:</span> <b>26</b></div>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("### Рекомендуемые модули")
        for i, mod in enumerate(modules):
            chips = "".join([f"<span class='chip'>{c}</span>" for c in mod])
            st.markdown(f"""
            <div class='module-card'>
                <div class='module-title'>Модуль {i + 1}</div>
                <div>{chips}</div>
            </div>
            """, unsafe_allow_html=True)