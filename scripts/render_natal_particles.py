# -*- coding: utf-8 -*-
"""Gera overlays RGBA de Natal (neve, estrelas, fumo, folhas) no Blender.

Uso:
    blender.exe -b -P scripts/render_natal_particles.py -- --out <dir> [--size 960x540] [--frames 192] [--fps 24] [--kinds snow,stars,smoke,leaves]

Cada overlay é renderizado com fundo transparente (film_transparent) como
sequência PNG RGBA. O chamador converte a sequência em .mov qtrle com alpha.
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path

import bpy
import mathutils


def _argv() -> list[str]:
    if "--" not in sys.argv:
        return []
    return sys.argv[sys.argv.index("--") + 1:]


def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--size", default="960x540")
    p.add_argument("--frames", type=int, default=192)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--kinds", default="snow,stars,smoke,leaves")
    return p.parse_args(_argv())


def _clear_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.materials, bpy.data.meshes, bpy.data.curves):
        for block in list(datablocks):
            if block.users == 0:
                datablocks.remove(block)


def _emission(name: str, color: tuple[float, float, float, float]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    em = nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color
    em.inputs["Strength"].default_value = 1.0
    tr = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    # No Mix Shader, fator 0 = Emission (opaco) e 1 = Transparent.
    mix.inputs[0].default_value = max(0.0, min(1.0, 1.0 - color[3]))
    mat.node_tree.links.new(em.outputs["Emission"], mix.inputs[1])
    mat.node_tree.links.new(tr.outputs["BSDF"], mix.inputs[2])
    mat.node_tree.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = "BLEND"
        except (TypeError, ValueError):
            pass
    if hasattr(mat, "surface_render_method"):
        try:
            mat.surface_render_method = "BLENDED"
        except (TypeError, ValueError):
            pass
    return mat


def _add_quad(name: str, x: float, y: float, size: float, mat: bpy.types.Material) -> bpy.types.Object:
    bpy.ops.mesh.primitive_plane_add(size=size, location=(x, y, 0.0))
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def _animate_linear(obj: bpy.types.Object, attr: str, start, end, frame_start: int, frame_end: int) -> None:
    setattr(obj, attr, start)
    obj.keyframe_insert(data_path=attr, frame=frame_start)
    setattr(obj, attr, end)
    obj.keyframe_insert(data_path=attr, frame=frame_end)
    action = obj.animation_data.action if obj.animation_data else None
    if not action:
        return
    fcurves = []
    if hasattr(action, "fcurves"):
        fcurves = list(action.fcurves)
    elif getattr(action, "layers", None):
        for layer in action.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    fcurves.extend(bag.fcurves)
    for fc in fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def _build_snow(rng: random.Random, frames: int, w: float, h: float) -> None:
    mat = _emission("neve", (1.0, 1.0, 1.0, 0.85))
    for i in range(150):
        size = rng.uniform(0.012, 0.042)
        x = rng.uniform(-w / 2, w / 2)
        y0 = rng.uniform(-h * 0.9, h * 0.9)
        fall = rng.uniform(h * 1.2, h * 3.0)
        obj = _add_quad(f"floco_{i:03d}", x, y0, size, mat)
        _animate_linear(obj, "location", (x, y0, 0.0),
                        (x + rng.uniform(-0.35, 0.35), y0 - fall, 0.0), 1, frames)
        _animate_linear(obj, "rotation_euler", (0.0, 0.0, rng.uniform(0, 6.28)),
                        (0.0, 0.0, rng.uniform(0, 6.28)), 1, frames)


def _build_stars(rng: random.Random, frames: int, w: float, h: float) -> None:
    mat = _emission("estrela", (1.0, 0.96, 0.78, 0.95))
    for i in range(110):
        size = rng.uniform(0.006, 0.016)
        x = rng.uniform(-w / 2, w / 2)
        y = rng.uniform(-h / 2, h / 2)
        obj = _add_quad(f"estrela_{i:03d}", x, y, size, mat)
        base = obj.scale.copy()
        for frame in range(1, frames + 1, max(8, frames // 12)):
            pulse = rng.uniform(0.45, 1.5)
            obj.scale = (base.x * pulse, base.y * pulse, base.z)
            obj.keyframe_insert(data_path="scale", frame=frame)


def _build_smoke(rng: random.Random, frames: int, w: float, h: float) -> None:
    mat = _emission("fumo", (0.72, 0.75, 0.80, 0.14))
    for i in range(45):
        size = rng.uniform(0.06, 0.20)
        x = rng.uniform(-w / 2, w / 2)
        y0 = rng.uniform(-h / 2 - 0.2, -h / 4)
        obj = _add_quad(f"fumo_{i:03d}", x, y0, size, mat)
        _animate_linear(obj, "location", (x, y0, 0.0),
                        (x + rng.uniform(-0.25, 0.25), h / 2 + 0.25, 0.0), 1, frames)
        s0 = rng.uniform(0.6, 1.0)
        s1 = rng.uniform(1.6, 2.8)
        obj.scale = (s0, s0, 1.0)
        obj.keyframe_insert(data_path="scale", frame=1)
        obj.scale = (s1, s1, 1.0)
        obj.keyframe_insert(data_path="scale", frame=frames)


def _build_leaves(rng: random.Random, frames: int, w: float, h: float) -> None:
    colors = [
        _emission("folha_verde", (0.36, 0.58, 0.22, 0.85)),
        _emission("folha_dourada", (0.80, 0.58, 0.20, 0.85)),
        _emission("folha_ave", (0.55, 0.70, 0.25, 0.85)),
    ]
    for i in range(100):
        size = rng.uniform(0.014, 0.032)
        x = rng.uniform(-w / 2, w / 2)
        y0 = h / 2 + rng.uniform(0.0, h * 0.3)
        y1 = -h / 2 - rng.uniform(0.0, h * 0.3)
        obj = _add_quad(f"folha_{i:03d}", x, y0, size, rng.choice(colors))
        _animate_linear(obj, "location", (x, y0, 0.0),
                        (x + rng.uniform(-0.35, 0.35), y1, 0.0), 1, frames)
        _animate_linear(obj, "rotation_euler", (0.0, 0.0, rng.uniform(0, 6.28)),
                        (0.0, 0.0, rng.uniform(0, 6.28)), 1, frames)


def _add_circle(name: str, x: float, y: float, radius: float, mat: bpy.types.Material) -> bpy.types.Object:
    bpy.ops.mesh.primitive_circle_add(vertices=20, radius=radius, fill_type="NGON", location=(x, y, 0.0))
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def _falling_parent(name: str, x: float, y0: float, y1: float, drift: float,
                    frames: int, spin: bool = True) -> bpy.types.Object:
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(x, y0, 0.0))
    parent = bpy.context.object
    parent.name = name
    _animate_linear(parent, "location", (x, y0, 0.0), (x + drift, y1, 0.0), 1, frames)
    if spin:
        _animate_linear(parent, "rotation_euler", (0.0, 0.0, 0.0),
                        (0.0, 0.0, math.tau), 1, frames)
    return parent


def _build_snowflakes(rng: random.Random, frames: int, w: float, h: float, diagonal: bool) -> None:
    """Flocos dendriticos: tres barras cruzadas a 60 graus (6 pontas)."""
    mat = _emission("floco", (0.94, 0.98, 1.0, 0.92))
    for i in range(115):
        size = rng.uniform(0.018, 0.045)
        x = rng.uniform(-w / 2, w / 2)
        y0 = rng.uniform(-h * 0.9, h * 0.9)
        fall = rng.uniform(h * 1.1, h * 3.2)
        drift = rng.uniform(0.25, 0.75) * fall if diagonal else rng.uniform(-0.30, 0.30)
        for copy in range(3):
            cy = y0 + copy * fall * 0.9
            parent = _falling_parent(f"floco_{i:03d}_{copy}", x, cy, cy - fall, drift, frames)
            for arm in range(3):
                bpy.ops.mesh.primitive_plane_add(size=size, location=(0.0, 0.0, 0.0))
                bar = bpy.context.object
                bar.name = f"braco_{i:03d}_{copy}_{arm}"
                bar.parent = parent
                bar.scale = (1.0, 0.12, 1.0)
                bar.rotation_euler.z = arm * math.pi / 3
                bar.data.materials.append(mat)


def _build_snowballs(rng: random.Random, frames: int, w: float, h: float, diagonal: bool) -> None:
    """Bolinhas brancas (circulos macicos) caindo."""
    mat = _emission("bolinha_neve", (1.0, 1.0, 1.0, 0.95))
    for i in range(120):
        radius = rng.uniform(0.007, 0.022)
        x = rng.uniform(-w / 2, w / 2)
        y0 = rng.uniform(-h * 0.9, h * 0.9)
        fall = rng.uniform(h * 1.1, h * 3.2)
        drift = rng.uniform(0.25, 0.75) * fall if diagonal else rng.uniform(-0.30, 0.30)
        for copy in range(3):
            cy = y0 + copy * fall * 0.9
            parent = _falling_parent(f"bolinha_{i:03d}_{copy}", x, cy, cy - fall, drift, frames, spin=False)
            ball = _add_circle(f"circulo_{i:03d}_{copy}", 0.0, 0.0, radius, mat)
            ball.parent = parent


def _build_hearts(rng: random.Random, frames: int, w: float, h: float) -> None:
    """Coracoes subindo devagar, com leve balanco."""
    mat = _emission("coracao", (1.0, 0.30, 0.46, 0.85))
    for i in range(40):
        size = rng.uniform(0.020, 0.055)
        x = rng.uniform(-w / 2, w / 2)
        y0 = rng.uniform(-h / 2 - 0.1, 0.0)
        y1 = h / 2 + rng.uniform(0.0, h * 0.25)
        parent = _falling_parent(f"coracao_{i:03d}", x, y0, y1,
                                 rng.uniform(-0.18, 0.18), frames, spin=False)
        coords = []
        for step in range(48):
            t = math.tau * step / 48
            px = 16 * math.sin(t) ** 3
            py = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
            coords.append(mathutils.Vector((px * size / 17.0, py * size / 17.0, 0.0)))
        faces = mathutils.geometry.tessellate_polygon([coords])
        mesh = bpy.data.meshes.new(f"malha_coracao_{i:03d}")
        mesh.from_pydata([tuple(v) for v in coords], [], [list(tri) for tri in faces])
        mesh.update()
        obj = bpy.data.objects.new(f"forma_coracao_{i:03d}", mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = parent
        obj.data.materials.append(mat)


def _build_notes(rng: random.Random, frames: int, w: float, h: float) -> None:
    """Acordes variados (1 a 3 notas) flutuando em toda a tela."""
    tones = [
        _emission("nota_dourada", (1.0, 0.87, 0.42, 0.94)),
        _emission("nota_creme", (1.0, 0.96, 0.80, 0.94)),
        _emission("nota_rosada", (1.0, 0.70, 0.76, 0.90)),
    ]
    for i in range(70):
        size = rng.uniform(0.020, 0.048)
        x = rng.uniform(-w / 2, w / 2)
        y0 = rng.uniform(-h * 0.85, h * 0.85)
        rise = rng.uniform(h * 0.7, h * 2.4)
        drift = rng.uniform(-0.35, 0.35) * rise
        mat = tones[i % len(tones)]
        chord = 1 + (i % 3)
        for copy in range(3):
            cy = y0 - copy * rise * 0.9
            parent = _falling_parent(f"acorde_{i:03d}_{copy}", x, cy, cy + rise, drift,
                                     frames, spin=False)
            for note_index in range(chord):
                hx = -note_index * size * 0.85
                head = _add_circle(f"cabeca_{i:03d}_{copy}_{note_index}", hx, 0.0, size * 0.40, mat)
                head.parent = parent
                head.rotation_euler.z = 0.4
                bpy.ops.mesh.primitive_plane_add(size=size, location=(hx + size * 0.36, size * 0.85, 0.0))
                stem = bpy.context.object
                stem.name = f"haste_{i:03d}_{copy}_{note_index}"
                stem.parent = parent
                stem.scale = (0.07, 1.0, 1.0)
                stem.data.materials.append(mat)
            if i % 4 == 0:
                bpy.ops.mesh.primitive_plane_add(size=size * 0.60,
                                                 location=(size * 0.60, size * 1.35, 0.0))
                flag = bpy.context.object
                flag.name = f"bandeira_{i:03d}_{copy}"
                flag.parent = parent
                flag.scale = (0.55, 0.10, 1.0)
                flag.rotation_euler.z = -0.5
                flag.data.materials.append(mat)


def _build_lights(rng: random.Random, frames: int, w: float, h: float) -> None:
    """Luzinhas de Natal em guirlandas, piscando (ruas e pracas)."""
    colors = [
        _emission("luz_dourada", (1.0, 0.78, 0.25, 0.95)),
        _emission("luz_vermelha", (1.0, 0.25, 0.22, 0.92)),
        _emission("luz_verde", (0.30, 0.85, 0.38, 0.92)),
    ]
    for i in range(95):
        lane = i % 3
        x = -w / 2 + (i / 95) * w * 1.04
        y = h / 2 - 0.10 - lane * 0.16 + math.sin(i * 0.7) * 0.05
        radius = rng.uniform(0.006, 0.013)
        obj = _add_circle(f"luz_{i:03d}", x, y, radius, colors[lane])
        base = obj.scale.copy()
        for frame in range(1, frames + 1, max(6, frames // 16)):
            pulse = rng.uniform(0.55, 1.55)
            obj.scale = (base.x * pulse, base.y * pulse, base.z)
            obj.keyframe_insert(data_path="scale", frame=frame)


def _font(path: str) -> bpy.types.VectorFont | None:
    candidate = Path(path)
    if not candidate.is_file():
        return None
    try:
        return bpy.data.fonts.load(str(candidate))
    except Exception:
        return None


def _animate_alpha(mat: bpy.types.Material, keys: list[tuple[int, float]]) -> None:
    mix = next((node for node in mat.node_tree.nodes if node.type == "MIX_SHADER"), None)
    if mix is None:
        return
    for frame, alpha in keys:
        mix.inputs[0].default_value = max(0.0, min(1.0, 1.0 - alpha))
        mix.inputs[0].keyframe_insert(data_path="default_value", frame=frame)
    action = mat.node_tree.animation_data.action if mat.node_tree.animation_data else None
    if action and hasattr(action, "fcurves"):
        for fc in action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def _text_object(name: str, body: str, font: bpy.types.VectorFont | None,
                 size: float, position: tuple[float, float], mat: bpy.types.Material) -> bpy.types.Object:
    curve = bpy.data.curves.new(name, type="FONT")
    curve.body = body
    curve.size = size
    curve.align_x = "CENTER"
    curve.extrude = 0.0
    if font is not None:
        curve.font = font
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (position[0], position[1], 0.0)
    obj.data.materials.append(mat)
    return obj


def _stardust(rng: random.Random, frames: int, w: float, h: float,
              count: int, cx: float = 0.0, cy: float = 0.0, spread: float = 1.0) -> None:
    mat = _emission("stardust", (1.0, 0.95, 0.70, 0.95))
    for i in range(count):
        x = cx + rng.uniform(-spread, spread) * (w / 2)
        y = cy + rng.uniform(-spread, spread) * (h / 2)
        radius = rng.uniform(0.003, 0.010)
        obj = _add_circle(f"poeira_{i:03d}", x, y, radius, mat)
        base = obj.scale.copy()
        for frame in range(1, frames + 1, max(6, frames // 14)):
            pulse = rng.uniform(0.25, 1.7)
            obj.scale = (base.x * pulse, base.y * pulse, base.z)
            obj.keyframe_insert(data_path="scale", frame=frame)


def _build_watermark(rng: random.Random, frames: int, w: float, h: float) -> None:
    """Texto prateado em duas linhas, pequeno, no canto inferior direito."""
    script = _font("C:/Windows/Fonts/SCRIPTBL.TTF") or _font("C:/Windows/Fonts/VLADIMIR.TTF")
    mat = _emission("prata_marca", (0.86, 0.89, 0.95, 0.90))
    x = w / 2 - 0.46
    top_y = -h / 2 + 0.31
    bottom_y = -h / 2 + 0.13
    merry = _text_object("marca_merry", "Merry", script, 0.135, (x, top_y), mat)
    christmas = _text_object("marca_christmas", "Christmas", script, 0.135, (x, bottom_y), mat)
    for text, base_y in ((merry, top_y), (christmas, bottom_y)):
        for frame, dy in ((1, 0.0), (frames // 3, 0.012), (2 * frames // 3, -0.010), (frames, 0.0)):
            text.location.y = base_y + dy
            text.keyframe_insert(data_path="location", frame=frame)

    star_mat = _emission("estrelinha_marca", (1.0, 1.0, 1.0, 0.95))
    for index, (sx, sy) in enumerate((
        (x + 0.40, top_y + 0.05), (x - 0.40, top_y + 0.05),
        (x + 0.40, bottom_y - 0.05), (x - 0.40, bottom_y - 0.05),
    )):
        star = _add_circle(f"brilho_marca_{index:02d}", sx, sy, 0.0055, star_mat)
        base = star.scale.copy()
        for frame in range(1, frames + 1, max(6, frames // 12)):
            pulse = rng.uniform(0.2, 1.8)
            star.scale = (base.x * pulse, base.y * pulse, base.z)
            star.keyframe_insert(data_path="scale", frame=frame)


def _build_opening(rng: random.Random, frames: int, w: float, h: float) -> None:
    """Saudação anos 50 escrita letra a letra, com stardust em cada letra."""
    script = _font("C:/Windows/Fonts/SCRIPTBL.TTF") or _font("C:/Windows/Fonts/VLADIMIR.TTF")
    serif = _font("C:/Windows/Fonts/BASKVILL.TTF") or _font("C:/Windows/Fonts/georgia.ttf")
    size = 0.48
    text = "Merry Christmas"
    tight = 0.92
    step = max(3, int(frames * 0.024))
    hold_end = int(frames * 0.82)

    # Mede os prefixos do texto inteiro: preserve kerning e os avanços reais
    # da caligrafia, evitando o espaçamento exagerado de letras isoladas.
    prefix = [0.0]
    for count in range(1, len(text) + 1):
        probe = _text_object(f"medida_{count:02d}", text[:count], script, size, (0.0, 0.0),
                             _emission(f"tmp_{count}", (1, 1, 1, 1)))
        bpy.context.view_layer.update()
        prefix.append(probe.dimensions.x)
        bpy.data.objects.remove(probe, do_unlink=True)
    left = -prefix[-1] / 2
    positions: list[tuple[float, float]] = []

    for position, char in enumerate(text):
        advance = prefix[position + 1] - prefix[position]
        center = (left + prefix[position] + advance / 2) * tight
        positions.append((center, 0.16))
        start = 1 + position * step
        mat = _emission(f"ouro_letra_{position:02d}", (1.0, 0.82, 0.42, 1.0))
        # Faux bold: duas camadas quase sobrepostas engrossam o traco script.
        for layer, (dx, dy) in enumerate(((0.0, 0.0), (-0.0035, -0.0025))):
            _text_object(f"letra_{position:02d}_{layer}", char, script, size,
                         (center + dx, 0.16 + dy), mat)
        _animate_alpha(mat, [
            (1, 0.0), (max(1, start - 1), 0.0), (start + 2, 1.0),
            (hold_end, 1.0), (frames, 0.0),
        ])
        if not char.strip():
            continue
        spark_mat = _emission(f"stardust_letra_{position:02d}", (1.0, 0.96, 0.72, 0.95))
        spark = _add_circle(f"faisca_letra_{position:02d}", center + rng.uniform(-0.01, 0.01),
                            0.16 + rng.uniform(-0.02, 0.03), rng.uniform(0.004, 0.009), spark_mat)
        _animate_alpha(spark_mat, [
            (1, 0.0), (max(1, start - 1), 0.0), (start + 1, 1.0),
            (start + 9, 0.0), (frames, 0.0),
        ])
        base = spark.scale.copy()
        for frame, factor in ((start, 0.4), (start + 3, 1.7), (start + 9, 0.2)):
            spark.scale = (base.x * factor, base.y * factor, base.z)
            spark.keyframe_insert(data_path="scale", frame=min(frame, frames))

    # Ponta dourada que "escreve", deslizando de letra em letra.
    if positions:
        pen_mat = _emission("ponta_escrita", (1.0, 0.90, 0.50, 1.0))
        pen = _add_circle("ponta_escrita", positions[0][0], positions[0][1], 0.010, pen_mat)
        for index, (px, py) in enumerate(positions):
            frame = min(frames, 1 + index * step)
            pen.location = (px, py, 0.0)
            pen.keyframe_insert(data_path="location", frame=frame)
        action = pen.animation_data.action if pen.animation_data else None
        if action:
            curves = []
            if hasattr(action, "fcurves"):
                curves = list(action.fcurves)
            elif getattr(action, "layers", None):
                for layer in action.layers:
                    for strip in layer.strips:
                        for bag in getattr(strip, "channelbags", []):
                            curves.extend(bag.fcurves)
            for fc in curves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
        typing_end = min(frames, 1 + len(text) * step)
        _animate_alpha(pen_mat, [(1, 1.0), (typing_end, 1.0),
                                 (min(frames, typing_end + 6), 0.0), (frames, 0.0)])

    cream = _emission("creme_abertura", (1.0, 0.95, 0.82, 1.0))
    _text_object("subtitulo_anos50", "Natal em Familia", serif, 0.18, (0.0, -0.22), cream)
    _animate_alpha(cream, [
        (1, 0.0), (min(frames - 2, 1 + len(text) * step + 6), 0.0),
        (min(frames - 1, 1 + len(text) * step + 16), 1.0),
        (hold_end, 1.0), (frames, 0.0),
    ])
    _stardust(rng, frames, w, h, 90, cx=0.0, cy=0.0, spread=0.85)

    # Estrelinhas de quatro pontas piscando ao redor do titulo.
    star_mat_color = (1.0, 0.93, 0.62, 0.95)
    for index in range(26):
        angle = math.tau * index / 26 + rng.uniform(-0.08, 0.08)
        radius_x = 0.95 + rng.uniform(0.0, 0.32)
        radius_y = 0.30 + rng.uniform(0.0, 0.22)
        sx = math.cos(angle) * radius_x
        sy = 0.16 + math.sin(angle) * radius_y
        mat = _emission(f"estrela_titulo_{index:02d}", star_mat_color)
        star = bpy.data.objects.new(f"estrela_titulo_{index:02d}",
                                    bpy.data.meshes.new(f"malha_estrela_{index:02d}"))
        bpy.context.scene.collection.objects.link(star)
        verts = [(0.0, 0.020, 0.0), (0.020, 0.0, 0.0),
                 (0.0, -0.020, 0.0), (-0.020, 0.0, 0.0), (0.007, 0.007, 0.0)]
        star.data.from_pydata(verts, [], [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
        star.data.materials.append(mat)
        star.location = (sx, sy, 0.0)
        base = star.scale.copy()
        for frame in range(1, frames + 1, max(7, frames // 12)):
            pulse = rng.uniform(0.25, 1.9)
            star.scale = (base.x * pulse, base.y * pulse, base.z)
            star.keyframe_insert(data_path="scale", frame=frame)
        _animate_alpha(mat, [
            (1, 0.0), (min(12, frames // 8), 0.0),
            (min(24, frames // 4), 1.0), (hold_end, 1.0), (frames, 0.0),
        ])


def main() -> None:
    args = _parse()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    width, height = (int(v) for v in args.size.lower().split("x"))
    aspect = width / height
    h = 2.0
    w = 2.0 * aspect
    kinds = [k.strip() for k in args.kinds.split(",") if k.strip()]

    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        try:
            scene.render.engine = "BLENDER_EEVEE"
        except TypeError:
            scene.render.engine = "CYCLES"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.fps = args.fps
    scene.frame_start = 1
    scene.frame_end = args.frames
    scene.view_settings.view_transform = "Standard"
    scene.camera = None
    cam_data = bpy.data.cameras.new("CameraOrtografica")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = w
    cam = bpy.data.objects.new("CameraOrtografica", cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.0, 0.0, 5.0)
    scene.camera = cam

    for kind in kinds:
        seeds = {
            "snow": 11, "stars": 22, "smoke": 33, "leaves": 44,
            "snowflakes_v": 55, "snowflakes_d": 66, "snowballs_v": 77,
            "snowballs_d": 88, "hearts": 99, "notes": 111, "lights": 222,
            "watermark": 333, "opening": 444,
        }
        rng = random.Random(seeds.get(kind, 999))
        _clear_scene()
        # A câmera é recriada após limpar a cena.
        cam_data = bpy.data.cameras.new(f"Cam_{kind}")
        cam_data.type = "ORTHO"
        cam_data.ortho_scale = w
        cam = bpy.data.objects.new(f"Cam_{kind}", cam_data)
        scene.collection.objects.link(cam)
        cam.location = (0.0, 0.0, 5.0)
        scene.camera = cam
        if kind == "snow":
            _build_snow(rng, args.frames, w, h)
        elif kind == "stars":
            _build_stars(rng, args.frames, w, h)
        elif kind == "smoke":
            _build_smoke(rng, args.frames, w, h)
        elif kind == "leaves":
            _build_leaves(rng, args.frames, w, h)
        elif kind == "snowflakes_v":
            _build_snowflakes(rng, args.frames, w, h, diagonal=False)
        elif kind == "snowflakes_d":
            _build_snowflakes(rng, args.frames, w, h, diagonal=True)
        elif kind == "snowballs_v":
            _build_snowballs(rng, args.frames, w, h, diagonal=False)
        elif kind == "snowballs_d":
            _build_snowballs(rng, args.frames, w, h, diagonal=True)
        elif kind == "hearts":
            _build_hearts(rng, args.frames, w, h)
        elif kind == "notes":
            _build_notes(rng, args.frames, w, h)
        elif kind == "lights":
            _build_lights(rng, args.frames, w, h)
        elif kind == "watermark":
            _build_watermark(rng, args.frames, w, h)
        elif kind == "opening":
            _build_opening(rng, args.frames, w, h)
        else:
            raise ValueError(f"Tipo desconhecido: {kind}")
        target = out / kind
        target.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(target / "frame_")  # Blender acrescenta 0001.png
        print(f"[NatalParticles] renderizando {kind}: {args.frames} frames -> {target}", flush=True)
        bpy.ops.render.render(animation=True)
    print("[NatalParticles] concluído", flush=True)


if __name__ == "__main__":
    main()
