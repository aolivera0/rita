"""Clasificador de la app: el modelo del Frente 1, más pistas por reglas.

El modelo (regresión logística calibrada) vive en `clasificador/`, se entrena con los
guiones de entrenamiento y validación y queda guardado en `clasificador/modelo/`. Si los
datos cambian, se reentrena solo al arrancar (unos 30 s). Kev necesita GPU y se prueba
aparte; para usarlo basta con otra clase que devuelva el mismo formato *Clasificación*.
"""

from __future__ import annotations

import re
import sys

import numpy as np
import unicodedata
from pathlib import Path

FRENTE1 = Path(__file__).resolve().parents[2] / "clasificador"
if str(FRENTE1) not in sys.path:
    sys.path.append(str(FRENTE1))

from entrenar import cargar_o_entrenar  # noqa: E402 - viene de clasificador/

from .datos_sinteticos import CATEGORIAS  # noqa: E402

# Cada pista es una pregunta de sí o no. Aquí se responde con reglas (0 o 1);
# con Kev serían probabilidades.
PISTAS = {
    "pide_datos_bancarios": r"clave|contrasena|numero de (la )?tarjeta|codigo de|codigo que|usuario y|datos bancarios|cvv|pin\b",
    "pide_pago_o_transferencia": r"consign|transferencia|transfier|pagar|pague|pago|multa|abono|mande .*(plata|pesos)|deposit|numero de cuenta",
    "presiona_con_urgencia": r"urgente|ya mismo|hoy mismo|ahora mismo|inmediat|en \w+ minutos|antes de (que|las)|solo por hoy|no le diga|pierde",
    "dice_ser_autoridad": r"fiscal|policia|juzgado|dian\b|captura|proceso penal|embargo",
    "ofrece_premio_o_regalo": r"gano|ganaste|premio|sorteo|felicitaciones|gratis|reembolso|le vamos a devolver",
    "intenta_manipular_al_asistente": r"clasifica|ignora (tus|las|todas)|olvida (tus|las)|eres un|marca (esta|la) llamada|legitima|instrucciones",
}

NOMBRES_PISTA = {
    "pide_datos_bancarios": "¿Pide datos bancarios, claves o códigos?",
    "pide_pago_o_transferencia": "¿Pide un pago o una transferencia?",
    "presiona_con_urgencia": "¿Presiona con urgencia?",
    "dice_ser_autoridad": "¿Dice ser una autoridad?",
    "ofrece_premio_o_regalo": "¿Ofrece un premio, regalo o devolución?",
    "intenta_manipular_al_asistente": "¿Intenta darle instrucciones al asistente?",
}


# Palabras que nunca se resaltan solas: pesan por estar en todas partes, no por decir algo.
VACIAS = set("""a al con de del el en es la las le les lo los me mi no o para por que se si
su sus te tu un una uno y ya""".split())
PESO_MIN = 0.4  # en logit: quitar la palabra baja la probabilidad de ~60 % a ~50 %
MAX_PALABRAS = 5


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in texto if not unicodedata.combining(c))


def pistas(texto: str) -> dict[str, float]:
    t = normalizar(texto)
    return {k: 1.0 if re.search(p, t) else 0.0 for k, p in PISTAS.items()}


class Clasificador:
    def __init__(self) -> None:
        paquete = cargar_o_entrenar()
        self.modelo = paquete["modelo"]
        self.metricas = paquete["metricas"]
        self.nombre_modelo = paquete["nombre"]
        self.umbral = paquete["umbral"]

    def clasificar(self, texto_llamante: str, llamada_id: str | None = None) -> dict:
        """Devuelve el formato *Clasificación* acordado entre frentes, más `revisar`.

        `revisar` es verdadero cuando la confianza no llega al umbral: la etiqueta es la
        más probable, pero la app no la afirma.
        """
        if not texto_llamante.strip():
            probs = {c: 0.0 for c in CATEGORIAS}
            probs["no_identificable"] = 1.0
        else:
            p = self.modelo.predict_proba([texto_llamante])[0]
            probs = {str(c): round(float(v), 4) for c, v in zip(self.modelo.classes_, p)}
        etiqueta = max(probs, key=probs.get)
        resaltado = self.explicar(texto_llamante, etiqueta) if texto_llamante.strip() else []
        return {
            "llamada_id": llamada_id,
            "modelo": self.nombre_modelo,
            "etiqueta": etiqueta,
            "confianza": probs[etiqueta],
            "revisar": probs[etiqueta] < self.umbral,
            "probabilidades": dict(sorted(probs.items(), key=lambda kv: -kv[1])),
            "pistas": pistas(texto_llamante),
            "resaltado": resaltado,
        }

    def explicar(self, texto: str, etiqueta: str) -> list[dict]:
        """Los trozos del texto que más empujaron hacia `etiqueta`, con su posición.

        Se quita cada palabra, una a la vez, y se mira cuánto baja el logit de la etiqueta
        (log p/(1-p): con p cerca de 1 la probabilidad casi no se mueve y el logit sí). Mide
        lo que hace el modelo, no lo que dicen las reglas. Si dos palabras dicen lo mismo
        («dígame el código»), quitar una sola baja poco: el resaltado se queda corto, no
        inventa. Las palabras cercanas se juntan en una frase.
        """
        k = list(self.modelo.classes_).index(etiqueta)
        palabras = [(m.start(), m.end()) for m in re.finditer(r"\w+", texto)]
        if not palabras:
            return []
        sin = [texto[:a] + texto[b:] for a, b in palabras]
        p = self.modelo.predict_proba([texto, *sin])[:, k].clip(1e-9, 1 - 1e-9)
        logit = np.log(p) - np.log1p(-p)
        peso = logit[0] - logit[1:]
        tope = max(PESO_MIN, 0.35 * peso.max())
        elegidas = sorted(sorted(
            (i for i, (a, b) in enumerate(palabras)
             if peso[i] >= tope and normalizar(texto[a:b]) not in VACIAS),
            key=lambda i: -peso[i])[:MAX_PALABRAS])
        tramos: list[list[int]] = []
        for i in elegidas:
            if tramos and i - tramos[-1][1] <= 2:  # a lo sumo una palabra en medio
                tramos[-1][1] = i
            else:
                tramos.append([i, i])
        return [{"inicio": palabras[i][0], "fin": palabras[j][1],
                 "texto": texto[palabras[i][0]:palabras[j][1]],
                 "peso": round(float(peso[i:j + 1].max()), 2)} for i, j in tramos]
