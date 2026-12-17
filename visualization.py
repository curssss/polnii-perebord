"""
Модуль визуализации коммутационного поля и коммутационной схемы.
Аналог графической подсистемы САПР печатных плат.

Реализует:
  - матрицу позиций (коммутационное поле) для размещения;
  - отрисовку коммутационной схемы (компоненты + цепи);
  - распределение схемы по скомпонованным печатным узлам (компоновка);
  - акцент на разъёме Xxxx (X1).
"""

import math
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, Rectangle
import networkx as nx


class PlacementVisualizer:
    """
    Визуализатор коммутационного поля и схемы.
    Работает поверх SchematicParser из Задания 1.
    """

    # Цветовая схема (единая для всех режимов)
    COLOR_BG        = "#f4f6f8"   # фон поля
    COLOR_GRID      = "#c8d0d8"   # линии сетки
    COLOR_COMP      = "#5b9bd5"   # обычный компонент
    COLOR_COMP_EDGE = "#2e5c8a"
    COLOR_CONNECTOR = "#e05a2b"   # разъём Xxxx
    COLOR_NET       = "#7fb069"   # цепь
    COLOR_TEXT      = "#1f2a36"

    def __init__(self, parser, grid_rows=None, grid_cols=None, cell_size=1.0):
        """
        parser      : SchematicParser (уже распарсенный)
        grid_rows   : число строк матрицы позиций (если None — авто)
        grid_cols   : число столбцов матрицы позиций (если None — авто)
        cell_size   : размер посадочного места (для масштаба)
        """
        self.parser = parser
        self.cell_size = cell_size

        self.components = sorted(parser.components)
        self.nets = parser.nets

        # Разъём — любой компонент, начинающийся с X
        self.connectors = [c for c in self.components if c.upper().startswith("X")]
        self.regular = [c for c in self.components if c not in self.connectors]

        # Авторазмер сетки: квадрат, вмещающий все компоненты + запас
        n = len(self.components)
        side = max(3, int(math.ceil(math.sqrt(n))) + 1)
        self.grid_rows = grid_rows or side
        self.grid_cols = grid_cols or side

        # Размещение: comp -> (row, col)
        self.placement = {}
        # Распределение по узлам (компоновка): node -> [comps]
        self.partition = {}

    # ------------------------------------------------------------------
    # 1. Размещение (матрица позиций)
    # ------------------------------------------------------------------
    def auto_place(self):
        """
        Автоматическое размещение:
          - разъём(ы) Xxxx — на левом краю поля (столбец 0),
            по центру по вертикали (типовое требование САПР);
          - остальные компоненты — заполняют сетку построчно,
            начиная со столбца 1 (чтобы не перекрывать разъём).
        """
        self.placement.clear()

        # --- разъёмы на левом краю ---
        for i, conn in enumerate(self.connectors):
            row = self.grid_rows // 2 - len(self.connectors) // 2 + i
            row = max(0, min(self.grid_rows - 1, row))
            self.placement[conn] = (row, 0)

        # --- остальные компоненты построчно ---
        free_cells = [
            (r, c)
            for r in range(self.grid_rows)
            for c in range(1, self.grid_cols)          # столбец 0 — под разъём
            if (r, c) not in self.placement.values()
        ]
        for comp, cell in zip(self.regular, free_cells):
            self.placement[comp] = cell

        return self.placement

    # ------------------------------------------------------------------
    # 2. Отрисовка коммутационного поля (матрица позиций)
    # ------------------------------------------------------------------
    def draw_field(self, ax=None, title="Коммутационное поле (матрица позиций)"):
        """
        Рисует сетку посадочных мест и размещённые компоненты.
        Разъём Xxxx выделен цветом и рамкой.
        """
        if ax is None:
            _, ax = plt.subplots(figsize=(9, 9))

        if not self.placement:
            self.auto_place()

        ax.set_facecolor(self.COLOR_BG)
        ax.set_xlim(-0.5, self.grid_cols - 0.5)
        ax.set_ylim(-0.5, self.grid_rows - 0.5)
        ax.invert_yaxis()            # строка 0 — сверху
        ax.set_aspect("equal")
        ax.set_xticks(range(self.grid_cols))
        ax.set_yticks(range(self.grid_rows))
        ax.grid(color=self.COLOR_GRID, linewidth=0.8, linestyle="--")
        ax.set_title(title, fontsize=12, fontweight="bold", color=self.COLOR_TEXT)
        ax.tick_params(labelsize=8)
        ax.set_xlabel("Столбец матрицы позиций", fontsize=9)
        ax.set_ylabel("Строка матрицы позиций", fontsize=9)

        # --- компоненты ---
        for comp, (r, c) in self.placement.items():
            is_conn = comp in self.connectors
            face = self.COLOR_CONNECTOR if is_conn else self.COLOR_COMP
            edge = "#7a2b12" if is_conn else self.COLOR_COMP_EDGE
            w = 0.8 if is_conn else 0.6
            h = 0.8 if is_conn else 0.6

            box = FancyBboxPatch(
                (c - w / 2, r - h / 2), w, h,
                boxstyle="round,pad=0.02,rounding_size=0.08",
                facecolor=face, edgecolor=edge, linewidth=2.0,
                alpha=0.95, zorder=3,
            )
            ax.add_patch(box)
            ax.text(c, r, comp, ha="center", va="center",
                    fontsize=7, fontweight="bold",
                    color="white", zorder=4)

        # --- легенда ---
        legend = [
            mpatches.Patch(color=self.COLOR_COMP, label="Компонент"),
            mpatches.Patch(color=self.COLOR_CONNECTOR,
                           label="Разъём (Xxxx) — край поля"),
            mpatches.Patch(facecolor="none", edgecolor=self.COLOR_GRID,
                           linestyle="--", label="Посадочное место"),
        ]
        ax.legend(handles=legend, loc="upper right", fontsize=8, framealpha=0.9)
        return ax

    # ------------------------------------------------------------------
    # 3. Отрисовка коммутационной схемы (список соединений)
    # ------------------------------------------------------------------
    def draw_schematic(self, ax=None, title="Коммутационная схема (список соединений)"):
        """
        Двудольный граф: компоненты ↔ цепи.
        Разъём Xxxx выделен цветом.
        """
        if ax is None:
            _, ax = plt.subplots(figsize=(11, 9))

        G = nx.Graph()
        for comp in self.components:
            G.add_node(comp, kind="comp",
                       color=self.COLOR_CONNECTOR if comp in self.connectors
                       else self.COLOR_COMP)
        for net, pins in self.nets.items():
            G.add_node(net, kind="net")

        for net, pins in self.nets.items():
            for pin in pins:
                comp = pin.split(".")[0]
                if comp in self.parser.components:
                    G.add_edge(comp, net)

        # Раскладка: компоненты по кругу, цепи — внутри
        pos = {}
        n_comp = len(self.components)
        for i, comp in enumerate(self.components):
            ang = 2 * math.pi * i / max(1, n_comp)
            pos[comp] = (math.cos(ang), math.sin(ang))
        nets_list = list(self.nets.keys())
        for j, net in enumerate(nets_list):
            ang = 2 * math.pi * j / max(1, len(nets_list))
            pos[net] = (0.45 * math.cos(ang), 0.45 * math.sin(ang))

        comp_nodes = [n for n in G.nodes if G.nodes[n]["kind"] == "comp"]
        net_nodes  = [n for n in G.nodes if G.nodes[n]["kind"] == "net"]
        comp_colors = [G.nodes[n]["color"] for n in comp_nodes]

        nx.draw_networkx_nodes(G, pos, nodelist=comp_nodes,
                               node_color=comp_colors, node_size=1800,
                               edgecolors="white", linewidths=2.0, ax=ax)
        nx.draw_networkx_nodes(G, pos, nodelist=net_nodes,
                               node_color=self.COLOR_NET, node_size=900,
                               node_shape="s", edgecolors="white",
                               linewidths=1.5, ax=ax)
        nx.draw_networkx_edges(G, pos, edge_color="#8a949e",
                               width=1.3, alpha=0.7, ax=ax)
        nx.draw_networkx_labels(G, pos, font_size=7, font_weight="bold",
                                font_color="white", ax=ax)

        ax.set_title(title, fontsize=12, fontweight="bold", color=self.COLOR_TEXT)
        ax.axis("off")
        legend = [
            mpatches.Patch(color=self.COLOR_COMP, label="Компонент"),
            mpatches.Patch(color=self.COLOR_CONNECTOR, label="Разъём Xxxx"),
            mpatches.Patch(color=self.COLOR_NET, label="Цепь"),
        ]
        ax.legend(handles=legend, loc="lower right", fontsize=8)
        return ax

    # ------------------------------------------------------------------
    # 4. Компоновка: распределение схемы по печатным узлам
    # ------------------------------------------------------------------
    def auto_partition(self, n_nodes=2):
        """
        Простая компоновка по связности:
          - разъём Xxxx всегда в узле 0 (он связывает блок с внешним миром);
          - остальные компоненты распределяются жадно по числу связей
            с уже назначенными компонентами (минимизация межблочных цепей).
        Возвращает dict[node -> list[comp]].
        """
        import networkx as nx
        G = nx.Graph()
        G.add_nodes_from(self.components)
        for net, pins in self.nets.items():
            comps = list({p.split(".")[0] for p in pins if "." in p})
            for i in range(len(comps)):
                for j in range(i + 1, len(comps)):
                    G.add_edge(comps[i], comps[j])

        self.partition = {k: [] for k in range(n_nodes)}

        # разъём — в узел 0
        assigned = set()
        for conn in self.connectors:
            self.partition[0].append(conn)
            assigned.add(conn)

        # жадно: каждый следующий — в узел с максимумом связей
        remaining = [c for c in self.components if c not in assigned]
        remaining.sort(key=lambda c: -G.degree(c))
        for comp in remaining:
            best_node, best_score = 0, -1
            for node in range(n_nodes):
                score = sum(1 for nb in G.neighbors(comp)
                            if nb in self.partition[node])
                if score > best_score:
                    best_score, best_node = score, node
            self.partition[best_node].append(comp)

        return self.partition

    def draw_partitioned(self, ax=None,
                         title="Компоновка: распределение схемы по печатным узлам"):
        """
        Отрисовка: каждый узел — рамка, внутри — компоненты.
        Межблочные цепи показаны линиями между узлами.
        """
        if ax is None:
            _, ax = plt.subplots(figsize=(12, 8))

        if not self.partition:
            self.auto_partition()

        ax.set_title(title, fontsize=12, fontweight="bold", color=self.COLOR_TEXT)
        ax.axis("off")

        n_nodes = len(self.partition)
        node_w, node_h = 1.0 / n_nodes * 0.9, 0.85
        node_x = [i / n_nodes + 0.05 for i in range(n_nodes)]
        node_y = [0.075] * n_nodes

        # рамки узлов
        for i in range(n_nodes):
            rect = Rectangle((node_x[i], node_y[i]), node_w, node_h,
                             facecolor="#eef3f8", edgecolor=self.COLOR_COMP_EDGE,
                             linewidth=2.0, zorder=1)
            ax.add_patch(rect)
            ax.text(node_x[i] + node_w / 2, node_y[i] + node_h - 0.05,
                    f"Печатный узел №{i + 1}", ha="center", va="top",
                    fontsize=10, fontweight="bold", color=self.COLOR_TEXT)

        # позиции компонентов внутри узлов (сетка)
        comp_pos = {}
        for i, comps in self.partition.items():
            cols = max(1, int(math.ceil(math.sqrt(len(comps)))))
            for k, comp in enumerate(comps):
                r, c = divmod(k, cols)
                x = node_x[i] + node_w * (c + 0.5) / cols
                y = node_y[i] + node_h - 0.15 - (r + 0.5) * 0.12
                comp_pos[comp] = (x, y)
                is_conn = comp in self.connectors
                color = self.COLOR_CONNECTOR if is_conn else self.COLOR_COMP
                ax.add_patch(FancyBboxPatch(
                    (x - 0.035, y - 0.025), 0.07, 0.05,
                    boxstyle="round,pad=0.004,rounding_size=0.008",
                    facecolor=color, edgecolor="white",
                    linewidth=1.0, zorder=3))
                ax.text(x, y, comp, ha="center", va="center",
                        fontsize=6, fontweight="bold", color="white", zorder=4)

        # межблочные связи (цепи, соединяющие разные узлы)
        comp2node = {c: i for i, comps in self.partition.items() for c in comps}
        for net, pins in self.nets.items():
            comps = list({p.split(".")[0] for p in pins if "." in p})
            nodes = {comp2node[c] for c in comps if c in comp2node}
            if len(nodes) > 1:
                src = next(iter(nodes))
                for dst in nodes:
                    if dst == src:
                        continue
                    ax.plot([comp_pos_center(node_x, node_w, src),
                             comp_pos_center(node_x, node_w, dst)],
                            [0.05, 0.05], color=self.COLOR_NET,
                            linewidth=1.2, alpha=0.6, zorder=2)

        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        return ax

    # ------------------------------------------------------------------
    # 5. Сводная панель (все три режима сразу)
    # ------------------------------------------------------------------
    def show_dashboard(self, n_nodes=2):
        """Показать три представления на одной фигуре."""
        self.auto_place()
        self.auto_partition(n_nodes=n_nodes)

        fig = plt.figure(figsize=(22, 7))
        gs = fig.add_gridspec(1, 3, wspace=0.25)

        self.draw_field(fig.add_subplot(gs[0, 0]))
        self.draw_schematic(fig.add_subplot(gs[0, 1]))
        self.draw_partitioned(fig.add_subplot(gs[0, 2]))

        fig.suptitle("Проектирующая подсистема: визуализация коммутационного поля "
                     "и коммутационной схемы (аналог графического редактора САПР)",
                     fontsize=13, fontweight="bold")
        plt.tight_layout(rect=[0, 0, 1, 0.95])
        plt.show()


def comp_pos_center(node_x, node_w, i):
    """Вспомогательная: X-центр узла i."""
    return node_x[i] + node_w / 2