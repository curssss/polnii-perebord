import pandas as pd
import numpy as np
import networkx as nx
import matplotlib.pyplot as plt


class SchematicParser:
    def __init__(self):
        self.components = set()
        self.nets = {}

    def parse_allegro_netlist(self, text_data):
        lines = text_data.strip().split('\n')
        parsing_nets = False

        current_net_name = None
        current_pins = []

        for line in lines:
            line = line.strip()
            if not line: continue

            if line.startswith('$NETS'):
                parsing_nets = True
                continue
            if line.startswith('$END'):
                if current_net_name:
                    self.nets[current_net_name] = current_pins
                parsing_nets = False
                continue

            if parsing_nets:
                if ';' in line:
                    if current_net_name:
                        self.nets[current_net_name] = current_pins

                    parts = line.split(';')
                    current_net_name = parts[0].strip()
                    pins_str = parts[1].strip().replace(',', '')
                    current_pins = pins_str.split()
                else:
                    pins_str = line.replace(',', '')
                    current_pins.extend(pins_str.split())

        if current_net_name:
            self.nets[current_net_name] = current_pins

        for net, pins in self.nets.items():
            for pin in pins:
                if '.' in pin:
                    self.components.add(pin.split('.')[0])

    def build_matrices(self):
        sorted_comps = sorted(list(self.components))
        sorted_nets = sorted(list(self.nets.keys()))

        all_pins = []
        for net, pins in self.nets.items():
            for pin in pins:
                if pin not in all_pins:
                    all_pins.append(pin)
        all_pins.sort()

        # --- Матрица B (Выводы x Элементы) ---
        matrix_b = pd.DataFrame(0, index=all_pins, columns=sorted_comps)
        for pin in all_pins:
            comp = pin.split('.')[0]
            if comp in sorted_comps:
                matrix_b.loc[pin, comp] = 1

        # --- Матрица A (Выводы x Цепи) ---
        matrix_a = pd.DataFrame(0, index=all_pins, columns=sorted_nets)
        for net, pins in self.nets.items():
            for pin in pins:
                if pin in all_pins:
                    matrix_a.loc[pin, net] = 1

        # --- Матрица Q (Элементы x Элементы) ---
        matrix_q = pd.DataFrame(0, index=sorted_comps, columns=sorted_comps)
        for net, pins in self.nets.items():
            comps_in_net = list(set([pin.split('.')[0] for pin in pins if '.' in pin]))
            for i in range(len(comps_in_net)):
                for j in range(i + 1, len(comps_in_net)):
                    c1 = comps_in_net[i]
                    c2 = comps_in_net[j]
                    matrix_q.loc[c1, c2] += 1
                    matrix_q.loc[c2, c1] += 1

        # --- Матрица R (ВГС) ---
        matrix_r = matrix_q.copy()

        return matrix_a, matrix_b, matrix_q, matrix_r


def calculate_distance_matrix(matrix_q):
    size = len(matrix_q)
    inf = 99999.0
    dist_matrix = pd.DataFrame(inf, index=matrix_q.index, columns=matrix_q.columns)

    for i in range(size):
        for j in range(size):
            if i == j:
                dist_matrix.iloc[i, j] = 0.0
            else:
                weight = matrix_q.iloc[i, j]
                if weight > 0:
                    dist_matrix.iloc[i, j] = 1.0 / weight

    for k in range(size):
        for i in range(size):
            for j in range(size):
                if dist_matrix.iloc[i, k] + dist_matrix.iloc[k, j] < dist_matrix.iloc[i, j]:
                    dist_matrix.iloc[i, j] = dist_matrix.iloc[i, k] + dist_matrix.iloc[k, j]

    dist_matrix[dist_matrix == inf] = 0.0
    # ИЗМЕНЕНИЕ: Округление до 3 знаков (тысячных)
    return dist_matrix.round(3)


def draw_graphs(parser, matrix_q):
    """
    Отрисовка трех графов: ГКС, ВГС и ГЭК
    """
    # --- 1. Построение ГКС ---
    G_gks = nx.Graph()
    for comp in parser.components:
        G_gks.add_node(comp, type='component')
    for net, pins in parser.nets.items():
        G_gks.add_node(net, type='net')
        for pin in pins:
            comp = pin.split('.')[0]
            if comp in parser.components:
                G_gks.add_edge(comp, net)

    # --- 2. Построение ВГС (с весами) ---
    G_vgs = nx.Graph()
    for comp in parser.components:
        G_vgs.add_node(comp)
    for i in range(len(matrix_q)):
        for j in range(i + 1, len(matrix_q)):
            weight = matrix_q.iloc[i, j]
            if weight > 0:
                G_vgs.add_edge(matrix_q.index[i], matrix_q.columns[j], weight=weight)

    # --- 3. Построение ГЭК (Граф Эквивалентных Компонентов) ---
    # Это граф без весов (только факт связи), часто используется для анализа топологии
    G_gek = nx.Graph()
    for comp in parser.components:
        G_gek.add_node(comp)
    for i in range(len(matrix_q)):
        for j in range(i + 1, len(matrix_q)):
            if matrix_q.iloc[i, j] > 0:
                G_gek.add_edge(matrix_q.index[i], matrix_q.columns[j])

    # --- Отрисовка ---
    plt.figure(figsize=(18, 6))  # Широкий холст для 3 графиков

    # 1. ГКС
    plt.subplot(1, 3, 1)
    plt.title("ГКС (Граф Коммутационной Схемы)")
    colors = ['lightblue' if G_gks.nodes[n]['type'] == 'component' else 'lightgreen' for n in G_gks.nodes]
    pos = nx.spring_layout(G_gks, seed=42)
    nx.draw(G_gks, pos, with_labels=True, node_color=colors,
            node_size=1500, font_size=8, font_weight='bold', edge_color='gray')

    # 2. ВГС
    plt.subplot(1, 3, 2)
    plt.title("ВГС (Взвешенный Граф Схемы)")
    pos = nx.spring_layout(G_vgs, seed=42)
    nx.draw_networkx_nodes(G_vgs, pos, node_color='lightblue', node_size=1500)
    nx.draw_networkx_labels(G_vgs, pos, font_size=10, font_weight='bold')
    edge_labels = nx.get_edge_attributes(G_vgs, 'weight')
    nx.draw_networkx_edges(G_vgs, pos, edge_color='gray', width=2)
    nx.draw_networkx_edge_labels(G_vgs, pos, edge_labels=edge_labels, font_size=9, font_color='red')

    # 3. ГЭК
    plt.subplot(1, 3, 3)
    plt.title("ГЭК (Граф Эквивалентных Компонентов)")
    pos = nx.spring_layout(G_gek, seed=42)
    nx.draw(G_gek, pos, with_labels=True, node_color='lightyellow',
            node_size=1500, font_size=10, font_weight='bold', edge_color='black', width=1.5)

    plt.tight_layout()
    plt.show()


# ==========================================
# ТЕСТОВЫЕ ДАННЫЕ
# ==========================================
test_data = """
$PACKAGES
K10-17! 39mk; C1
K10-17! 39mk; C2
K561TB1! K561TB1; DD1
L-1344YT! L-1344YT; HL1
MLT! 510k; R1
MLT! 510k; R2
MLT! 1k; R3
KM1-I! SB; SB1
KM1-I! SB; SB2
KD510A! KD510A; VD1
KD510A! KD510A; VD2
KD510A! KD510A; VD3
KD510A! KD510A; VD4
SNP! SNP; X1
$NETS
16;  DD1.16 DD1.5 SB2.1 HL1.1,
     DD1.6
8;  DD1.8 DD1.11 DD1.4 X1.2,
     DD1.7 SB1.2 C2.1 C1.1,
     DD1.10 DD1.13
N00559;  VD2.2 SB1.1 VD1.2
N00601;  DD1.9 VD4.1 C2.2 VD2.1,
     R2.1
N00732;  VD4.2 R2.2 DD1.14
N00857;  VD3.2 DD1.3 DD1.15 R1.2
N00793;  VD3.1 R1.1 DD1.12 VD1.1,
     C1.2
N01153;  DD1.1 R3.1
N01299;  SB2.2 X1.1
N01417;  HL1.2 R3.2
$END
"""

# ==========================================
# ЗАПУСК
# ==========================================

# ==========================================
# ЗАПУСК (выполняется только если запустить jj.py напрямую)
# ==========================================
if __name__ == "__main__":
    parser = SchematicParser()
    parser.parse_allegro_netlist(test_data)

    mat_a, mat_b, mat_q, mat_r = parser.build_matrices()
    mat_d = calculate_distance_matrix(mat_q)

    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)

    print("\n" + "=" * 70)
    print("МАТРИЦА A (Выводы x Цепи)")
    print("=" * 70)
    print(mat_a)

    print("\n" + "=" * 70)
    print("МАТРИЦА B (Выводы x Элементы)")
    print("=" * 70)
    print(mat_b)

    print("\n" + "=" * 70)
    print("МАТРИЦА Q (Связность элементов)")
    print("=" * 70)
    print(mat_q)

    print("\n" + "=" * 70)
    print("МАТРИЦА R (ВГС - Взвешенный граф схемы)")
    print("=" * 70)
    print(mat_r)

    print("\n" + "=" * 70)
    print("МАТРИЦА D (Матрица расстояний, точность до тысячных)")
    print("=" * 70)
    print(mat_d)

    print("\n" + "=" * 70)
    print("ВЫВОД МАТРИЦ ЗАВЕРШЕН. СТРОИМ ГРАФЫ (ГКС, ВГС, ГЭК)...")
    print("=" * 70)
    draw_graphs(parser, mat_q)