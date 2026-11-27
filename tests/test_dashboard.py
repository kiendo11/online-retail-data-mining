"""Dashboard checks against real saved results; no generated experimental data."""

import importlib.util
import unittest
from unittest.mock import patch

from src.dashboard import data
from src.dashboard import icons


class DashboardDataTests(unittest.TestCase):
    def test_local_icons_have_no_external_content(self):
        for name in icons.NAMES:
            svg = icons.svg(name)
            self.assertIn('stroke-width="1.9"', svg)
            self.assertNotIn("<script", svg)
            self.assertNotIn("href=", svg)
        with self.assertRaises(ValueError):
            icons.svg("../unknown")

    def test_all_saved_cluster_counts(self):
        for algorithm in ["K-Means", "Agglomerative"]:
            for k in range(2, 9):
                _, metrics, profiles = data.clustering_result(algorithm, k)
                self.assertEqual(len(profiles), k)
                self.assertEqual(profiles.customers.sum(), 4334)
                self.assertEqual(metrics.k, k)

    def test_customer_lookup_matches_saved_model_profiles(self):
        for config in ["log1p_standardized_kmeans_k2", "log1p_standardized_agglomerative_k2"]:
            clients = data.customers(config_id=config)
            self.assertEqual(len(clients), 4334)
            self.assertFalse(clients.CustomerID.duplicated().any())
            self.assertEqual(set(clients.group), {"engaged", "occasional"})

    def test_full_premise_and_exact_product_matching(self):
        frame = data.rules()
        compound = frame.loc[frame.antecedent.str.contains(" ")].iloc[0]
        premise = compound.antecedent.split()
        matched = data.filter_rules(frame, compound.group, premise)
        self.assertTrue(
            (
                (matched.antecedent == compound.antecedent)
                & (matched.consequent == compound.consequent)
            ).any()
        )
        partial = data.filter_rules(frame, compound.group, premise[:1])
        self.assertFalse(partial.antecedent.eq(compound.antecedent).any())
        self.assertTrue(data.filter_rules(frame, compound.group, ["NO_SUCH_PRODUCT"]).empty)

    def test_comparison_retains_denominators(self):
        frame = data.comparison()
        self.assertEqual(set(frame.group), set(data.GROUPS))
        error = (frame.support - frame.joint_count / frame.n_baskets).abs().max()
        self.assertLess(error, 1e-12)

    def test_profiles_named_from_rfm(self):
        selected = data.metadata(data.METRICS + "clustering_selection.json")
        for key in ["selected_config_id", "alternative_config_id"]:
            profile = data.named_profiles(selected[key]).set_index("Nhóm khách hàng")
            self.assertLess(
                profile.loc[data.GROUPS["engaged"], "Recency_median"],
                profile.loc[data.GROUPS["occasional"], "Recency_median"],
            )


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Install requirements-dashboard.txt")
class DashboardAppTests(unittest.TestCase):
    def test_cluster_slider_updates_results_and_persists(self):
        app = self.app()
        app.button(key="nav_1").click().run()
        original = app.metric[0].value
        app.slider(key="cluster_k").set_value(4).run()
        self.assertFalse(app.exception)
        self.assertNotEqual(app.metric[0].value, original)
        self.assertEqual(len(app.dataframe[0].value), 4)
        self.assertFalse(any(s.key == "customer_id" for s in app.selectbox))
        app.button(key="nav_0").click().run()
        app.button(key="nav_1").click().run()
        self.assertEqual(app.slider(key="cluster_k").value, 4)
        app.selectbox(key="algorithm").set_value("Agglomerative").run()
        self.assertEqual(len(app.dataframe[0].value), 4)
        self.assertFalse(
            any('<div class="analysis-note callout-error"' in item.value for item in app.markdown)
        )
        app.slider(key="cluster_k").set_value(2).run()
        self.assertTrue(app.selectbox(key="customer_id"))

    def test_customer_lookup_is_available_without_terminal_instructions(self):
        app = self.app()
        app.button(key="nav_1").click().run()
        app.selectbox(key="customer_id").set_value("12347").run()
        self.assertTrue(any("12347" in item.value for item in app.markdown))
        self.assertEqual(len(app.code), 0)
        app.selectbox(key="algorithm").set_value("Agglomerative").run()
        self.assertEqual(app.selectbox(key="customer_id").value, "12347")
        self.assertFalse(app.exception)
        self.assertFalse(
            any('<div class="analysis-note callout-error"' in item.value for item in app.markdown)
        )

    def test_missing_customer_data_has_no_terminal_commands(self):
        app = self.app()
        with patch("src.dashboard.data.customers", side_effect=data.MissingResult("missing.csv")):
            app.button(key="nav_1").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.code), 0)
        self.assertTrue(any("Chưa có dữ liệu khách hàng" in i.value for i in app.markdown))

    def app(self):
        from streamlit.testing.v1 import AppTest

        return AppTest.from_file(str(data.ROOT / "app.py"), default_timeout=25).run()

    def test_navigation_and_empty_result(self):
        app = self.app()
        for index, name in enumerate(
            ["Tổng quan", "Phân khúc khách hàng", "Sản phẩm mua kèm", "So sánh phân khúc"]
        ):
            app.button(key=f"nav_{index}").click().run()
            self.assertFalse(app.exception, name)
            self.assertFalse(
                any(
                    '<div class="analysis-note callout-error"' in item.value
                    for item in app.markdown
                ),
                name,
            )
            self.assertEqual(app.session_state["current_page"], name)
        self.assertEqual(len(app.radio), 0)
        app.button(key="nav_2").click().run()
        app.multiselect[0].set_value([]).run()
        self.assertFalse(app.exception)
        self.assertTrue(any("Không có luật" in element.value for element in app.markdown))

    def test_filters_survive_navigation(self):
        app = self.app()
        app.button(key="nav_2").click().run()
        app.selectbox(key="rule_group").set_value("engaged").run()
        app.multiselect(key="basket").set_value([]).run()
        app.slider(key="min_support").set_value(2.0).run()
        app.slider(key="min_confidence").set_value(75).run()
        app.number_input(key="min_lift").set_value(3.0).run()
        app.button(key="nav_1").click().run()
        app.selectbox(key="algorithm").set_value("Agglomerative").run()
        app.button(key="nav_3").click().run()
        compared = app.dataframe[0].value
        self.assertEqual(
            compared["Đạt ngưỡng support?"].tolist(),
            compared["Support (%)"].ge(2.0).map({True: "Đạt", False: "Chưa đạt"}).tolist(),
        )
        self.assertTrue(any("Ngưỡng support đối chiếu: 2%" in i.value for i in app.markdown))
        pairs = (
            data.comparison()[["antecedent", "consequent"]]
            .drop_duplicates()
            .sort_values(["antecedent", "consequent"])
        )
        app.selectbox(key="comparison_rule").set_value(tuple(pairs.iloc[1])).run()
        rule = app.selectbox(key="comparison_rule").value
        app.button(key="nav_0").click().run()
        app.button(key="nav_3").click().run()
        self.assertEqual(app.selectbox(key="comparison_rule").value, rule)
        app.button(key="nav_1").click().run()
        self.assertEqual(app.selectbox(key="algorithm").value, "Agglomerative")
        app.button(key="nav_2").click().run()
        self.assertFalse(any(button.key == "refresh_results" for button in app.button))
        self.assertFalse(app.exception)
        self.assertEqual(app.selectbox(key="rule_group").value, "engaged")
        self.assertEqual(app.multiselect(key="basket").value, [])
        self.assertEqual(app.slider(key="min_support").value, 2.0)
        self.assertEqual(app.slider(key="min_confidence").value, 75)
        self.assertEqual(app.number_input(key="min_lift").value, 3.0)

    def test_missing_results_are_explained(self):
        with patch("src.dashboard.data.metadata", side_effect=data.MissingResult("missing.json")):
            app = self.app()
        self.assertFalse(app.exception)
        self.assertTrue(
            any('<div class="analysis-note callout-warning"' in item.value for item in app.markdown)
        )
        self.assertTrue(any("missing.json" in item.value for item in app.markdown))


if __name__ == "__main__":
    unittest.main()
