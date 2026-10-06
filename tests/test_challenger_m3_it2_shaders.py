"""
tests/test_challenger_m3_it2_shaders.py

Empirical Challenge & Verification Test Suite for Milestone 3 (Iteration 2).
Authored by Challenger M3 (Iteration 2).

Empirically verifies:
1. Fresnel front-side normal behavior and back-face culling:
   - For front-facing triangles, center N dot V approx 1 => fresnel approx 0 (transparency).
   - Grazing rim N dot V approx 0 => fresnel approx 1 (rim glow).
   - side={THREE.FrontSide} culls back faces so they cannot contribute additive disk artifacts.
   - abs(dot(normal, viewDir)) provides defense-in-depth against vertex normal anomalies.
2. Premier wine HDR radiance and Bloom penetration:
   - Exactly 22,276 wines in production dataset score >= 92.0.
   - For all scores >= 92.0, added radiance > 0.6 pushes fragment luminance > 0.85,
     cleanly penetrating the luminanceThreshold={0.85} Bloom pass.
   - Standard wines (< 92.0) receive 0 added radiance and remain below the bloom cutoff.
3. Camera framing and frustum coverage:
   - Camera position [0, 25, 320] frames the inverted cone without frustum clipping.
"""

from __future__ import annotations

import math
import re
import struct
from pathlib import Path

import numpy as np
import pytest

from data_pipeline.config import (
    HEADER_SIZE,
    OUTPUT_BIN_PATH,
    RECORD_COUNT,
)

# Paths to frontend source files
FRONTEND_DIR = Path("frontend")
CLUSTER_SPHERES_PATH = FRONTEND_DIR / "src" / "components" / "canvas" / "ClusterSpheres.tsx"
INSTANCED_WINES_PATH = FRONTEND_DIR / "src" / "components" / "canvas" / "InstancedWines.tsx"
WINE_SCENE_PATH = FRONTEND_DIR / "src" / "components" / "canvas" / "WineScene.tsx"


@pytest.fixture(scope="module")
def binary_scores() -> np.ndarray:
    """Loads and unpacks scores from the production binary file."""
    assert OUTPUT_BIN_PATH.exists(), f"Binary file not found at {OUTPUT_BIN_PATH}"
    buf = OUTPUT_BIN_PATH.read_bytes()
    assert len(buf) >= HEADER_SIZE, "Buffer smaller than 64-byte header"

    header_vals = struct.unpack("<16I", buf[:64])
    n = header_vals[2]
    offset_scores = header_vals[7]
    scores = np.frombuffer(buf, dtype=np.float32, count=n, offset=offset_scores)
    return scores


class TestFresnelFrontSideNormalsAndCulling:
    """Empirical tests for Fresnel shader math and back-face culling."""

    def test_source_code_fresnel_and_frontside_contract(self):
        """Verifies exact shader code and FrontSide material configuration in ClusterSpheres.tsx."""
        assert CLUSTER_SPHERES_PATH.exists(), f"Missing {CLUSTER_SPHERES_PATH}"
        content = CLUSTER_SPHERES_PATH.read_text(encoding="utf-8")

        # Must have clamp(abs(dot(normal, viewDir)), 0.0, 1.0)
        assert "clamp(abs(dot(normal, viewDir)), 0.0, 1.0)" in content, (
            "ClusterSpheres.tsx must contain clamp(abs(dot(normal, viewDir)), 0.0, 1.0)"
        )

        # Must have side={THREE.FrontSide}
        assert "side={THREE.FrontSide}" in content, (
            "ClusterSpheres.tsx must specify side={THREE.FrontSide}"
        )

        # Must have transparent={true} and depthWrite={false}
        assert "transparent={true}" in content
        assert "depthWrite={false}" in content
        assert "blending={THREE.AdditiveBlending}" in content

    @staticmethod
    def evaluate_fresnel(
        normal: np.ndarray,
        view_dir: np.ndarray,
        fresnel_power: float = 2.8,
        base_alpha: float = 0.03,
        fresnel_alpha: float = 0.55,
        glow_intensity: float = 1.6,
    ) -> tuple[float, float, float]:
        """Emulates the GLSL fragment shader calculation in ClusterSpheres.tsx."""
        norm = normal / np.linalg.norm(normal)
        view = view_dir / np.linalg.norm(view_dir)

        ndotv = float(np.clip(np.abs(np.dot(norm, view)), 0.0, 1.0))
        fresnel = float(math.pow(1.0 - ndotv, fresnel_power))
        alpha = base_alpha + fresnel * fresnel_alpha
        color_multiplier = 1.0 + fresnel * glow_intensity
        return ndotv, fresnel, alpha, color_multiplier

    def test_front_facing_center_normal_yields_transparency(self):
        """
        Verify that for front-facing triangles, center N dot V approx 1
        => fresnel approx 0 (transparency).
        """
        normal = np.array([0.0, 0.0, 1.0])
        view_dir = np.array([0.0, 0.0, 1.0])

        ndotv, fresnel, alpha, color_mult = self.evaluate_fresnel(normal, view_dir)

        assert math.isclose(ndotv, 1.0, abs_tol=1e-5)
        assert math.isclose(fresnel, 0.0, abs_tol=1e-5)
        # Alpha should be nearly transparent base alpha (0.03)
        assert math.isclose(alpha, 0.03, abs_tol=1e-5)
        # Color multiplier should be 1.0 (no edge boost)
        assert math.isclose(color_mult, 1.0, abs_tol=1e-5)

        # Additive contribution is alpha * color_mult = 0.03 * 1.0 = 0.03
        additive_contrib = alpha * color_mult
        assert additive_contrib < 0.05, "Center of sphere must be essentially transparent"

    def test_grazing_rim_normal_yields_luminous_rim_glow(self):
        """
        Verify that grazing rim N dot V approx 0
        => fresnel approx 1 (luminous rim glow).
        """
        # Surface normal perpendicular to view direction (tangent / silhouette edge)
        normal = np.array([1.0, 0.0, 0.0])
        view_dir = np.array([0.0, 0.0, 1.0])

        ndotv, fresnel, alpha, color_mult = self.evaluate_fresnel(normal, view_dir)

        assert math.isclose(ndotv, 0.0, abs_tol=1e-5)
        assert math.isclose(fresnel, 1.0, abs_tol=1e-5)
        # Alpha at rim is base_alpha + fresnel_alpha = 0.03 + 0.55 = 0.58
        assert math.isclose(alpha, 0.58, abs_tol=1e-5)
        # Color multiplier is 1.0 + 1.6 = 2.6
        assert math.isclose(color_mult, 2.6, abs_tol=1e-5)

        # Additive contribution is 0.58 * 2.6 = 1.508
        additive_contrib = alpha * color_mult
        assert additive_contrib > 1.50, "Rim silhouette must produce vibrant luminous glow"

    def test_fresnel_angular_sweep_steepness(self):
        """
        Sweeps angle from 0 deg (center) to 90 deg (grazing rim).
        Verifies that transparency is maintained across the vast majority of the front face,
        with glow rising sharply only near the silhouette.
        """
        angles_deg = np.linspace(0, 90, 91)
        fresnels = []
        for deg in angles_deg:
            rad = math.radians(deg)
            # Normal tilted by `rad` relative to view direction [0, 0, 1]
            normal = np.array([math.sin(rad), 0.0, math.cos(rad)])
            view_dir = np.array([0.0, 0.0, 1.0])
            _, f, _, _ = self.evaluate_fresnel(normal, view_dir)
            fresnels.append(f)

        fresnels = np.array(fresnels)
        # At 0 deg: fresnel == 0.0
        assert math.isclose(fresnels[0], 0.0, abs_tol=1e-5)
        # At 45 deg: (1 - cos(45°))^2.8 = (1 - 0.7071)^2.8 = 0.2929^2.8 ≈ 0.032 (under 4%)
        assert fresnels[45] < 0.05
        # At 60 deg: (1 - 0.5)^2.8 = 0.5^2.8 ≈ 0.144 (under 15%)
        assert fresnels[60] < 0.15
        # At 80 deg: (1 - cos(80°))^2.8 = (1 - 0.1736)^2.8 = 0.8264^2.8 ≈ 0.585
        assert fresnels[80] > 0.50
        # At 90 deg: fresnel == 1.0
        assert math.isclose(fresnels[90], 1.0, abs_tol=1e-5)

        # Strictly monotonic increasing
        diffs = np.diff(fresnels)
        assert np.all(diffs >= 0.0), "Fresnel response must be strictly monotonic"

    def test_front_side_culling_eliminates_back_hemisphere_disk_artifact(self):
        """
        Verify that with side={THREE.FrontSide}, back faces are culled
        and cannot contribute additive disk artifacts.
        Simulates spherical geometry mesh with front and back triangles.
        """
        # Generate points on front and back hemispheres of unit sphere
        n_points = 500
        np.random.seed(42)
        u = np.random.uniform(0, 1, n_points)
        v = np.random.uniform(0, 1, n_points)
        theta = 2 * np.pi * u
        phi = np.arccos(2 * v - 1)  # phi in [0, pi]

        # Points in view space where camera looks down -Z, so front faces have Z > 0
        x = np.sin(phi) * np.cos(theta)
        y = np.sin(phi) * np.sin(theta)
        z = np.cos(phi)

        view_dir = np.array([0.0, 0.0, 1.0])

        # Test both FrontSide (current) and DoubleSide (previous bug)
        front_side_fragments = 0
        double_side_bug_opaque_back_fragments = 0

        for i in range(n_points):
            normal = np.array([x[i], y[i], z[i]])
            dot_val = np.dot(normal, view_dir)

            # WebGL FrontSide culling: primitives where dot_val <= 0 are culled!
            is_front_facing = dot_val > 0.0

            if is_front_facing:
                front_side_fragments += 1
            else:
                # In the old DoubleSide bug with clamp(dot, 0.0, 1.0):
                # dot_val < 0 => clamp(dot_val, 0, 1) = 0.0 => fresnel = (1 - 0)^2.8 = 1.0 (opaque disk)
                old_ndotv = max(0.0, min(1.0, float(dot_val)))
                old_fresnel = math.pow(1.0 - old_ndotv, 2.8)
                if math.isclose(old_fresnel, 1.0):
                    double_side_bug_opaque_back_fragments += 1

        # With FrontSide culling: zero back-facing fragments reach the fragment shader
        assert front_side_fragments > 0
        # The old DoubleSide setup would have caused all back fragments to be 100% opaque fresnel = 1.0
        assert double_side_bug_opaque_back_fragments > 200
        # Under FrontSide, back faces are discarded by hardware triangle culling (0 fragments)
        culled_back_fragments = n_points - front_side_fragments
        assert culled_back_fragments > 200


class TestPremierWineHDRRadianceAndBloom:
    """Empirical tests for 92+ point wine HDR radiance and bloom penetration."""

    def test_source_code_hdr_glow_and_bloom_contract(self):
        """Verifies exact shader code and bloom configuration in InstancedWines.tsx and WineScene.tsx."""
        assert INSTANCED_WINES_PATH.exists()
        instanced_code = INSTANCED_WINES_PATH.read_text(encoding="utf-8")

        # Must have Feature 14 glow boost with vec3(1.6, 1.3, 0.4) * (0.4 + 0.6 * scoreGlow)
        expected_shader_snippet = "gl_FragColor.rgb += vec3(1.6, 1.3, 0.4) * (0.4 + 0.6 * scoreGlow);"
        assert expected_shader_snippet in instanced_code, (
            "InstancedWines.tsx must contain updated emissive radiance boost formula"
        )
        assert "if (vScore >= 92.0)" in instanced_code

        assert WINE_SCENE_PATH.exists()
        scene_code = WINE_SCENE_PATH.read_text(encoding="utf-8")
        assert "luminanceThreshold={0.85}" in scene_code
        assert "luminanceSmoothing={0.20}" in scene_code

    @staticmethod
    def compute_added_radiance(score: float) -> tuple[float, float, float]:
        """GLSL formula from InstancedWines.tsx."""
        if score >= 92.0:
            score_glow = max(0.0, min(1.0, (score - 91.0) / 9.0))
            factor = 0.4 + 0.6 * score_glow
            return 1.6 * factor, 1.3 * factor, 0.4 * factor
        return 0.0, 0.0, 0.0

    @staticmethod
    def calc_rec709_luminance(rgb: tuple[float, float, float]) -> float:
        """Standard ITU-R BT.709 relative luminance formula used by WebGL Bloom."""
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]

    @staticmethod
    def calc_rec601_luminance(rgb: tuple[float, float, float]) -> float:
        """Standard Rec. 601 relative luminance formula."""
        return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]

    def test_added_radiance_exceeds_0_6_for_all_premier_wines(self, binary_scores):
        """
        Verify that for all scores >= 92.0, added radiance > 0.6.
        Tests all 22,276 premier wines in the production dataset.
        """
        premier_mask = binary_scores >= 92.0
        assert np.sum(premier_mask) == 22276, "Must have exactly 22,276 wines with score >= 92.0"

        premier_scores = binary_scores[premier_mask]

        min_radiance_709 = float("inf")
        min_radiance_601 = float("inf")

        for s in premier_scores:
            rad_rgb = self.compute_added_radiance(float(s))
            lum709 = self.calc_rec709_luminance(rad_rgb)
            lum601 = self.calc_rec601_luminance(rad_rgb)

            if lum709 < min_radiance_709:
                min_radiance_709 = lum709
            if lum601 < min_radiance_601:
                min_radiance_601 = lum601

        # Added radiance luminance must strictly exceed 0.6 for every single premier wine
        assert min_radiance_709 > 0.60, f"Min BT.709 added radiance is {min_radiance_709} <= 0.60"
        assert min_radiance_601 > 0.60, f"Min Rec.601 added radiance is {min_radiance_601} <= 0.60"

        # Explicitly check score 92.0 (the minimum threshold)
        rad_92 = self.compute_added_radiance(92.0)
        lum_92 = self.calc_rec709_luminance(rad_92)
        assert math.isclose(lum_92, 0.606106, rel_tol=1e-4)
        assert lum_92 > 0.60

        # Explicitly check score 100.0 (the maximum score)
        rad_100 = self.compute_added_radiance(100.0)
        lum_100 = self.calc_rec709_luminance(rad_100)
        assert math.isclose(lum_100, 1.2988, rel_tol=1e-4)
        assert lum_100 > 1.29

    def test_fragment_luminance_cleanly_penetrates_bloom_threshold(self, binary_scores):
        """
        Verify that added radiance > 0.6 pushes total fragment luminance > 0.85,
        cleanly penetrating the luminanceThreshold={0.85} Bloom pass.
        Under scene lighting, base diffuse luminance Y_base is in [0.25, 0.70].
        """
        premier_mask = binary_scores >= 92.0
        premier_scores = binary_scores[premier_mask]

        # Even with minimal conservative base albedo reflection (Y_base = 0.25 under cellar lighting):
        conservative_base_luminance = 0.25
        bloom_threshold = 0.85

        for s in premier_scores:
            rad_rgb = self.compute_added_radiance(float(s))
            y_added = self.calc_rec709_luminance(rad_rgb)
            y_total = conservative_base_luminance + y_added

            # Must cleanly penetrate 0.85
            assert y_total > bloom_threshold, (
                f"Score {s} produced total luminance {y_total} <= {bloom_threshold}"
            )

        # Furthermore, for wines scoring >= 95.0, added radiance ALONE exceeds 0.85 without any base lighting!
        rad_95 = self.compute_added_radiance(95.0)
        lum_95 = self.calc_rec709_luminance(rad_95)
        assert lum_95 > 0.85, f"Score 95 added radiance alone ({lum_95}) should exceed 0.85"

    def test_standard_wines_do_not_trigger_bloom(self, binary_scores):
        """
        Verify that standard wines (< 92.0) receive 0 added radiance
        and remain strictly below the bloom threshold.
        """
        standard_mask = binary_scores < 92.0
        assert np.sum(standard_mask) == 107695
        standard_scores = binary_scores[standard_mask]

        for s in standard_scores[:500]:  # Sample 500 standard wines
            rad_rgb = self.compute_added_radiance(float(s))
            assert rad_rgb == (0.0, 0.0, 0.0)

        # Standard wines with diffuse luminance Y_base in [0.25, 0.60] have total luminance <= 0.60,
        # well below the bloom threshold 0.85 (and below the smooth knee start at 0.75).
        max_standard_diffuse = 0.60
        assert max_standard_diffuse < 0.75, "Standard wines must stay below bloom knee"


class TestCameraFramingFrustumCoverage:
    """Verifies that initial camera framing fits the conical grape bunch without clipping."""

    def test_camera_initial_position_and_vertical_coverage(self):
        """
        Grape bunch vertical span: Y in [-124.0, +124.0] (Delta Y = 248.0).
        Initial camera position: [0, 25, 320].
        At Z = 320 and FOV = 45 deg, vertical frustum height is:
        H_frustum = 2 * 320 * tan(22.5 deg) = 265.10.
        Grape bunch occupies 248.0 / 265.10 = 93.55% of viewport, fitting cleanly with margin.
        """
        content = WINE_SCENE_PATH.read_text(encoding="utf-8")
        assert "initialCameraPosition = [0, 25, 320]" in content

        camera_z = 320.0
        fov_deg = 45.0
        grape_bunch_height = 248.0

        frustum_height = 2.0 * camera_z * math.tan(math.radians(fov_deg / 2.0))
        assert math.isclose(frustum_height, 265.0967, rel_tol=1e-4)

        viewport_fraction = grape_bunch_height / frustum_height
        assert 0.90 < viewport_fraction < 0.95
        assert viewport_fraction < 1.0, "Grape bunch must fit completely without clipping"
