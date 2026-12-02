"""Catálogo del Marco Técnico Contable colombiano: marcos (grupos), normas que los integran, su estado de vigencia
en Colombia y los decretos que las incorporaron, modificaron o derogaron.

Las fechas de aplicación son las de los decretos colombianos (las fechas de vigencia propias de cada estándar
internacional no rigen en Colombia: Ley 1314 de 2009, art. 14, y el artículo de vigencia de cada decreto).
Revisado contra la normatividad vigente publicada por MinCIT (corte: Decreto 701 de 2026).
"""

COLP = "https://normativa.colpensiones.gov.co/colpensiones/compilacion/docs/"
MINCIT = "https://www.mincit.gov.co/temas-interes/convergencias-niifs-y-nias/normatividad-vigente"

# ------------------------------------------------------------------ decretos y su efecto
DECRETOS = {
    "d2784-2012": {"n": "Decreto 2784 de 2012", "f": "2012-12-28", "u": COLP + "decreto_2784_2012.htm",
                   "d": "Marco técnico normativo del Grupo 1 (NIIF plenas). Compilado en el DUR 2420 de 2015."},
    "d2706-2012": {"n": "Decreto 2706 de 2012", "f": "2012-12-27", "u": MINCIT,
                   "d": "Marco técnico normativo de información financiera para las microempresas. Compilado como Anexo 3 del DUR 2420."},
    "d3022-2013": {"n": "Decreto 3022 de 2013", "f": "2013-12-27", "u": MINCIT,
                   "d": "Marco técnico normativo del Grupo 2 (NIIF para las Pymes). Compilado en el DUR 2420."},
    "d302-2015": {"n": "Decreto 302 de 2015", "f": "2015-02-20", "u": MINCIT,
                  "d": "Marco técnico de las normas de aseguramiento de la información (NAI). Compilado como Anexo 4 del DUR 2420."},
    "d2420-2015": {"n": "Decreto 2420 de 2015", "f": "2015-12-14", "u": "dur-2420.html",
                   "d": "Decreto Único Reglamentario de las normas de contabilidad, información financiera y aseguramiento de la información."},
    "d2496-2015": {"n": "Decreto 2496 de 2015", "f": "2015-12-23", "u": MINCIT,
                   "d": "Anexo 1.1 (Grupo 1, aplicable desde el 1 de enero de 2017; NIIF 15 desde el 1 de enero de 2018) y Anexo 2.1 (modificaciones de 2015 a la NIIF para las Pymes, desde el 1 de enero de 2017)."},
    "d2101-2016": {"n": "Decreto 2101 de 2016", "f": "2016-12-22", "u": MINCIT,
                   "d": "Título 5 y Anexo 5: entidades que no cumplen la hipótesis de negocio en marcha (desde el 1 de enero de 2018)."},
    "d2131-2016": {"n": "Decreto 2131 de 2016", "f": "2016-12-22", "u": MINCIT,
                   "d": "Anexo 1.2 del Grupo 1, aplicable desde el 1 de enero de 2018."},
    "d2132-2016": {"n": "Decreto 2132 de 2016", "f": "2016-12-22", "u": MINCIT,
                   "d": "Anexo 4.1 de aseguramiento, aplicable desde el 1 de enero de 2018."},
    "d2170-2017": {"n": "Decreto 2170 de 2017", "f": "2017-12-22", "u": MINCIT,
                   "d": "Anexo 1.3 del Grupo 1 (NIIF 16, desde el 1 de enero de 2019) y Anexo 4.2 de aseguramiento (desde el 1 de enero de 2019)."},
    "d2483-2018": {"n": "Decreto 2483 de 2018", "f": "2018-12-28", "u": MINCIT,
                   "d": "Anexos técnicos compilatorios No. 1 (Grupo 1) y No. 2 (NIIF para las Pymes, Grupo 2)."},
    "d2270-2019": {"n": "Decreto 2270 de 2019", "f": "2019-12-13", "u": COLP + "decreto_2270_2019.htm",
                   "d": "Anexo técnico compilatorio y actualizado 1-2019 (Grupo 1) y 4-2019 (aseguramiento), aplicables desde el 1 de enero de 2020; Anexo 6-2019 (sistema documental contable)."},
    "d1432-2020": {"n": "Decreto 1432 de 2020", "f": "2020-11-05", "u": MINCIT,
                   "d": "Modificación a la NIIF 16 (reducciones del alquiler relacionadas con el covid-19)."},
    "d938-2021": {"n": "Decreto 938 de 2021", "f": "2021-08-19",
                  "u": "https://www.funcionpublica.gov.co/eva/gestornormativo/norma.php?i=169128",
                  "d": "Anexo técnico 2021 del Grupo 1: modifica las NIC 1, 16, 37, 39 y 41 y las NIIF 1, 3, 4, 7, 9 y 16; aplicable desde el 1 de enero de 2023 (la reforma de la tasa de interés de referencia podía aplicarse desde 2021)."},
    "d1670-2021": {"n": "Decreto 1670 de 2021", "f": "2021-12-09", "u": COLP + "decreto_1670_2021.htm",
                   "d": "Modifica los artículos 1.1.2.1, 1.1.2.4 y 1.1.3.1 del DUR 2420 (requisitos de los Grupos 2 y 3) y deroga los numerales 1.1 a 1.4 del Anexo 3; rige desde el 1 de enero de 2023."},
    "d1611-2022": {"n": "Decreto 1611 de 2022", "f": "2022-08-05", "u": COLP + "decreto_1611_2022.htm",
                   "d": "Anexo técnico 2022 del Grupo 1: modifica las NIC 1, 8 y 12 y la NIIF 16; aplicable desde el 1 de enero de 2024."},
    "d1271-2024": {"n": "Decreto 1271 de 2024", "f": "2024-10-15", "u": COLP + "decreto_1271_2024.htm",
                   "d": "Incorpora la NIIF 17 Contratos de Seguro al Grupo 1 y deroga la NIIF 4 (fechas modificadas por el Decreto 217 de 2026)."},
    "d217-2026": {"n": "Decreto 217 de 2026", "f": "2026-03-05", "u": COLP + "decreto_0217_2026.htm",
                  "d": "Régimen de transición de la NIIF 17: aplicable desde el 1 de enero de 2028 (artículo 1.1.4.1.5 del DUR 2420)."},
    "d701-2026": {"n": "Decreto 701 de 2026", "f": "2026-07-07",
                  "u": "https://www.alcaldiabogota.gov.co/sisjur/normas/Norma1.jsp?i=193644",
                  "d": "Anexos técnicos 2026 de los Grupos 1 y 2 (enmiendas del IASB de 2022 y 2023): NIIF 16, NIC 1, NIC 7, NIIF 7, NIC 12 y NIC 21; Sección 29 de la NIIF para las Pymes. Aplicables desde el 9 de julio de 2026."},
}

MARCOS = {
    "g1": {"n": "Grupo 1 — NIIF plenas", "corto": "Grupo 1",
           "d": "Emisores de valores, entidades de interés público y entidades de tamaño grande que cumplen los requisitos del artículo 1.1.1.1 del DUR 2420. Anexo 1 del DUR 2420.",
           "arts": ["1.1.1.1", "1.1.1.2", "1.1.1.3", "1.1.1.4", "1.1.1.5", "1.1.1.6"], "comp": "anexo1"},
    "g2": {"n": "Grupo 2 — NIIF para las Pymes", "corto": "Grupo 2",
           "d": "Entidades que no aplican el Grupo 1 ni el Grupo 3 (artículo 1.1.2.1 del DUR 2420). Anexo 2 del DUR 2420.",
           "arts": ["1.1.2.1", "1.1.2.2", "1.1.2.3", "1.1.2.4", "1.1.2.6"], "comp": "anexo2"},
    "g3": {"n": "Grupo 3 — Microempresas", "corto": "Grupo 3",
           "d": "Norma de información financiera para las microempresas (artículo 1.1.3.1 del DUR 2420, modificado por el Decreto 1670 de 2021). Anexo 3 del DUR 2420; norma colombiana publicada aquí completa.",
           "arts": ["1.1.3.1", "1.1.3.2", "1.1.3.3"], "comp": "anexo3"},
    "ase": {"n": "Aseguramiento de la información — NIA, NICC, NIER, NIEA, NISR y Código de Ética", "corto": "Aseguramiento",
            "d": "Normas de aseguramiento de la información y Código de Ética (Parte 2 del Libro 1 y Anexo 4 del DUR 2420).",
            "arts": ["1.2.1.1", "1.2.1.2", "1.2.1.5", "1.2.1.6", "1.2.1.7", "1.2.1.8", "1.2.1.9"], "comp": "anexo4-nia"},
    "otr": {"n": "Otros marcos — liquidación, sistema documental y regímenes especiales", "corto": "Otros marcos",
            "d": "Entidades que no cumplen la hipótesis de negocio en marcha (Anexo 5), normas sobre sistema documental contable (Anexo 6-2019) y regímenes especiales (Título 4).",
            "arts": ["1.1.5.1", "1.1.4.1.1", "1.1.4.1.2", "1.1.4.5.1", "1.1.4.6.1"], "comp": "anexo5"},
}

# ------------------------------------------------------------------ normas
# estado: v = vigente, p = vigencia futura o en proyecto, s = sustituida/derogada, pa = vigente parcialmente
G1_MOD = {  # modificaciones posteriores a la compilación de 2019 (decreto -> normas que modifica)
    "d1432-2020": ["niif-16"],
    "d938-2021": ["nic-1", "nic-16", "nic-37", "nic-39", "nic-41", "niif-1", "niif-3", "niif-4", "niif-7", "niif-9", "niif-16"],
    "d1611-2022": ["nic-1", "nic-8", "nic-12", "niif-16"],
    "d701-2026": ["niif-16", "nic-1", "nic-7", "niif-7", "nic-12", "nic-21"],
}

APLICA = {
    "d1432-2020": "Decreto 1432 de 2020 (concesiones de alquiler por el covid-19)",
    "d938-2021": "Decreto 938 de 2021 (aplicable desde el 1 de enero de 2023)",
    "d1611-2022": "Decreto 1611 de 2022 (aplicable desde el 1 de enero de 2024)",
    "d701-2026": "Decreto 701 de 2026 (aplicable desde el 9 de julio de 2026)",
    "d1271-2024": "Decreto 1271 de 2024 y Decreto 217 de 2026 (derogatoria desde el 1 de enero de 2028)",
}

EXTRA_G1 = {
    # normas que no están en la compilación oficial de 2020 (derogadas antes o incorporadas después)
    "nic-11": {"sigla": "NIC 11", "nombre": "Contratos de Construcción", "estado": "s", "reemplazo": "niif-15",
               "nota": "Sustituida por la NIIF 15 desde el 1 de enero de 2018 (Decreto 2496 de 2015)."},
    "nic-17": {"sigla": "NIC 17", "nombre": "Arrendamientos", "estado": "s", "reemplazo": "niif-16",
               "nota": "Sustituida por la NIIF 16 desde el 1 de enero de 2019 (Decreto 2170 de 2017, compilado en el Decreto 2483 de 2018)."},
    "nic-18": {"sigla": "NIC 18", "nombre": "Ingresos de Actividades Ordinarias", "estado": "s", "reemplazo": "niif-15",
               "nota": "Sustituida por la NIIF 15 desde el 1 de enero de 2018 (Decreto 2496 de 2015)."},
    "ciniif-4": {"sigla": "CINIIF 4", "nombre": "Determinación de si un Acuerdo contiene un Arrendamiento", "estado": "s", "reemplazo": "niif-16",
                 "nota": "Sustituida por la NIIF 16 desde el 1 de enero de 2019."},
    "ciniif-13": {"sigla": "CINIIF 13", "nombre": "Programas de Fidelización de Clientes", "estado": "s", "reemplazo": "niif-15",
                  "nota": "Sustituida por la NIIF 15 desde el 1 de enero de 2018."},
    "ciniif-15": {"sigla": "CINIIF 15", "nombre": "Acuerdos para la Construcción de Inmuebles", "estado": "s", "reemplazo": "niif-15",
                  "nota": "Sustituida por la NIIF 15 desde el 1 de enero de 2018."},
    "ciniif-18": {"sigla": "CINIIF 18", "nombre": "Transferencias de Activos procedentes de Clientes", "estado": "s", "reemplazo": "niif-15",
                  "nota": "Sustituida por la NIIF 15 desde el 1 de enero de 2018."},
    "sic-15": {"sigla": "SIC-15", "nombre": "Arrendamientos Operativos—Incentivos", "estado": "s", "reemplazo": "niif-16",
               "nota": "Sustituida por la NIIF 16 desde el 1 de enero de 2019."},
    "sic-27": {"sigla": "SIC-27", "nombre": "Evaluación de la Esencia de las Transacciones que Adoptan la Forma Legal de un Arrendamiento",
               "estado": "s", "reemplazo": "niif-16", "nota": "Sustituida por la NIIF 16 desde el 1 de enero de 2019."},
    "sic-31": {"sigla": "SIC-31", "nombre": "Ingresos—Permutas de Servicios de Publicidad", "estado": "s", "reemplazo": "niif-15",
               "nota": "Sustituida por la NIIF 15 desde el 1 de enero de 2018."},
    "niif-17": {"sigla": "NIIF 17", "nombre": "Contratos de Seguro", "estado": "p",
                "nota": "Incorporada por el Decreto 1271 de 2024; aplicable a los estados financieros del Grupo 1 desde el 1 de enero de 2028 "
                        "(Decreto 217 de 2026, artículo 1.1.4.1.5 del DUR 2420), con simplificaciones para vigilados por la Superintendencia Financiera (artículo 1.1.4.1.4).",
                "decretos": ["d1271-2024", "d217-2026"], "url": COLP + "decreto_1271_2024.htm"},
    "niif-18": {"sigla": "NIIF 18", "nombre": "Presentación e Información a Revelar en los Estados Financieros", "estado": "p",
                "nota": "No incorporada aún: el CTCP recomendó su incorporación y MinCIT publicó en 2026 el proyecto de decreto. Cuando se expida, sustituirá a la NIC 1.",
                "decretos": [], "url": MINCIT},
}
NOTAS_G1 = {
    "niif-4": ("pa", "Vigente hasta el 31 de diciembre de 2027: el Decreto 1271 de 2024 la deroga desde el 1 de enero de 2028, fecha en que aplica la NIIF 17 (Decreto 217 de 2026).", "niif-17"),
    "nic-39": ("pa", "Sustituida en lo sustancial por la NIIF 9 desde el 1 de enero de 2018; se conserva para la opción de contabilidad de coberturas y la exención temporal de las aseguradoras.", "niif-9"),
    "nic-1": ("v", "Vigente. Se prevé su sustitución por la NIIF 18 cuando esta se incorpore (proyecto de decreto de 2026).", None),
    "niif-15": ("v", "Vigente desde el 1 de enero de 2018; sustituyó a las NIC 11 y 18 y a las CINIIF 13, 15 y 18 y la SIC-31.", None),
    "niif-16": ("v", "Vigente desde el 1 de enero de 2019; sustituyó a la NIC 17, la CINIIF 4 y las SIC-15 y 27.", None),
    "niif-9": ("v", "Vigente desde el 1 de enero de 2018; sustituyó en lo sustancial a la NIC 39.", None),
}

NIA_NOMBRES = {
    "nia-200": "Objetivos globales del auditor independiente y realización de la auditoría de conformidad con las NIA",
    "nia-210": "Acuerdo de los términos del encargo de auditoría", "nia-220": "Control de calidad de la auditoría de estados financieros",
    "nia-230": "Documentación de auditoría", "nia-240": "Responsabilidades del auditor con respecto al fraude",
    "nia-250": "Consideración de las disposiciones legales y reglamentarias", "nia-260": "Comunicación con los responsables del gobierno de la entidad",
    "nia-265": "Comunicación de las deficiencias en el control interno", "nia-300": "Planificación de la auditoría de estados financieros",
    "nia-315": "Identificación y valoración de los riesgos de incorrección material", "nia-320": "Importancia relativa o materialidad",
    "nia-330": "Respuestas del auditor a los riesgos valorados", "nia-402": "Entidad que utiliza una organización de servicios",
    "nia-450": "Evaluación de las incorrecciones identificadas", "nia-500": "Evidencia de auditoría",
    "nia-501": "Evidencia de auditoría — consideraciones específicas para determinadas áreas", "nia-505": "Confirmaciones externas",
    "nia-510": "Encargos iniciales de auditoría — saldos de apertura", "nia-520": "Procedimientos analíticos", "nia-530": "Muestreo de auditoría",
    "nia-540": "Auditoría de estimaciones contables", "nia-550": "Partes vinculadas", "nia-560": "Hechos posteriores al cierre",
    "nia-570": "Empresa en funcionamiento", "nia-580": "Manifestaciones escritas", "nia-600": "Auditorías de estados financieros de grupos",
    "nia-610": "Utilización del trabajo de los auditores internos", "nia-620": "Utilización del trabajo de un experto del auditor",
    "nia-700": "Formación de la opinión y emisión del informe de auditoría", "nia-701": "Comunicación de las cuestiones clave de la auditoría",
    "nia-705": "Opinión modificada en el informe de auditoría", "nia-706": "Párrafos de énfasis y párrafos sobre otras cuestiones",
    "nia-710": "Información comparativa", "nia-720": "Responsabilidad del auditor con respecto a otra información",
    "nia-800": "Auditorías de estados financieros preparados con un marco de información con fines específicos",
    "nia-805": "Auditorías de un solo estado financiero o de un elemento, cuenta o partida", "nia-810": "Encargos para informar sobre estados financieros resumidos",
    "nicc-1": "Control de calidad en las firmas de auditoría", "nier-2400": "Encargos de revisión de estados financieros históricos",
    "nier-2410": "Revisión de información financiera intermedia realizada por el auditor independiente",
    "marco-aseguramiento": "Marco internacional de encargos de aseguramiento", "niea-3000": "Encargos de aseguramiento distintos de la auditoría o de la revisión",
    "niea-3400": "Examen de información financiera prospectiva", "niea-3402": "Informes de aseguramiento sobre los controles en las organizaciones de servicios",
    "niea-3410": "Encargos de aseguramiento sobre declaraciones de gases de efecto invernadero",
    "niea-3420": "Encargos para informar sobre la compilación de información financiera pro forma incluida en un folleto",
    "nisr-4400": "Encargos para realizar procedimientos acordados sobre información financiera", "nisr-4410": "Encargos de compilación",
    "etica-a": "Código de Ética — Parte A: aplicación general del código", "etica-b": "Código de Ética — Parte B: profesionales de la contabilidad en ejercicio",
    "etica-c": "Código de Ética — Parte C: profesionales de la contabilidad en la empresa",
}
NOMBRES_FIX = {
    "nic-20": "Contabilización de las Subvenciones del Gobierno e Información a Revelar sobre Ayudas Gubernamentales",
    "niif-1": "Adopción por Primera Vez de las Normas Internacionales de Información Financiera",
    "ciniif-5": "Derechos por la Participación en Fondos para el Retiro del Servicio, la Restauración y la Rehabilitación Medioambiental",
    "ciniif-6": "Obligaciones surgidas de la Participación en Mercados Específicos—Residuos de Aparatos Eléctricos y Electrónicos",
    "ciniif-7": "Aplicación del Procedimiento de Reexpresión según la NIC 29 Información Financiera en Economías Hiperinflacionarias",
    "ciniif-14": "NIC 19—El Límite de un Activo por Beneficios Definidos, Obligación de Mantener un Nivel Mínimo de Financiación y su Interacción",
    "sic-10": "Ayudas Gubernamentales—Sin Relación Específica con Actividades de Operación",
    "sic-25": "Impuesto a las Ganancias—Cambios en la Situación Fiscal de la Entidad o de sus Accionistas",
}
SIGLA_ASE = {"nia": "NIA", "nicc": "NICC", "nier": "NIER", "niea": "NIEA", "nisr": "NISR"}

OTRAS_NORMAS = {
    "liq": {"sigla": "Anexo 5", "nombre": "Entidades que no cumplen la hipótesis de negocio en marcha", "marco": "otr", "estado": "v",
            "nota": "Adicionado por el Decreto 2101 de 2016; aplicable desde el 1 de enero de 2018 a los procesos de liquidación y a las entidades que cambian a la base del valor neto de liquidación.",
            "url": "dur-2420.html#anexo-5", "comp": "anexo5"},
    "doc": {"sigla": "Anexo 6-2019", "nombre": "Sistema documental contable (estados financieros extraordinarios, asientos, libros, pensiones de jubilación)",
            "marco": "otr", "estado": "v", "nota": "Incorporado por el Decreto 2270 de 2019; deroga las disposiciones vigentes del Decreto 2649 de 1993 en esas materias.",
            "comp": "anexo6"},
    "d2649": {"sigla": "Decreto 2649 de 1993", "nombre": "Reglamento general de la contabilidad (PCGA anteriores)", "marco": "otr", "estado": "s",
              "nota": "Sustituido por los marcos técnicos de la Ley 1314 de 2009 (DUR 2420); sus disposiciones remanentes fueron derogadas por el Anexo 6-2019 del Decreto 2270 de 2019. Solo conserva efectos para fines tributarios en los casos que la ley señala.",
              "reemplazo": None},
    "d2650": {"sigla": "Decreto 2650 de 1993", "nombre": "Plan Único de Cuentas para comerciantes", "marco": "otr", "estado": "s",
              "nota": "Sin aplicación obligatoria para los preparadores de los Grupos 1, 2 y 3; los planes de cuentas se adaptan a los marcos técnicos (concepto reiterado del CTCP).",
              "reemplazo": None},
}

# DOT y DOP del CTCP (número -> título corto, fecha, marco)
DOTS = {
    "1": ("Contabilidad bajo los nuevos marcos técnicos normativos", "2015", ["g1", "g2", "g3"]),
    "2": ("NIIF completas — Marco conceptual", "2015", ["g1"]),
    "3": ("NIIF para las Pymes — Marco conceptual", "2015", ["g2"]),
    "4": ("NIIF completas — Aplicación por primera vez", "2015", ["g1"]),
    "5": ("NIIF para las Pymes — Adopción por primera vez", "2015", ["g2"]),
    "6": ("NIIF completas — Propiedades, planta y equipo", "2015", ["g1"]),
    "7": ("NIIF para las Pymes — Propiedades, planta y equipo", "2015", ["g2"]),
    "8": ("NIIF completas — Activos y pasivos financieros", "2015", ["g1"]),
    "9": ("NIIF para las Pymes — Activos y pasivos financieros", "2015", ["g2"]),
    "10": ("NIIF completas — Combinaciones de negocios", "2015", ["g1"]),
    "11": ("NIIF para las Pymes — Combinaciones de negocios", "2015", ["g2"]),
    "14": ("Entidades sin ánimo de lucro (ESAL)", "2015", ["g2", "g3"]),
    "15": ("Propiedades horizontales de uso residencial o mixto, grupos 2 y 3 (actualizada)", "2024", ["g2", "g3"]),
    "16": ("Interacción entre la base contable y la fiscal durante los cuatro años de transición", "2015", ["g1", "g2", "g3"]),
    "17": ("Revisoría fiscal para pequeñas entidades — Parte I: tipos de dictamen", "2019", ["ase"]),
    "18": ("Aplicación de las normas de información financiera y de aseguramiento por la pandemia del covid-19", "2020", ["g1", "g2", "g3", "ase"]),
    "19": ("Aplicación de las NCIF en el sector salud", "2020", ["g1", "g2"]),
    "20": ("Criptoactivos: gestión contable en Colombia", "2022", ["g1", "g2"]),
    "21": ("Aplicación de las NCIF en el sector de la economía solidaria", "2023", ["g1", "g2", "g3"]),
}
DOPS = {
    "12": ("Orientaciones pedagógicas para la enseñanza de las NIIF y la NIIF para las Pymes", "2015", ["g1", "g2"]),
    "13": ("Orientaciones pedagógicas para la enseñanza de las NIA", "2015", ["ase"]),
    "22": ("Información de sostenibilidad en los reportes financieros", "2024", ["g1", "g2"]),
    "23": ("Propuesta para la construcción de programas de educación en Contaduría Pública", "2025", []),
}


def frase(s: str) -> str:
    s = s.strip().rstrip(".")
    return s[:1].upper() + s[1:].lower() if s.isupper() else s


def construir(indice: dict) -> dict:
    """indice: data/mtc/indice_compilaciones.json -> catálogo {clave: norma}."""
    out = {}
    for comp, c in indice.items():
        for k, n in c["normas"].items():
            pref = k.split("-")[0]
            if pref in ("nic", "niif", "ciniif", "sic", "mc"):
                marco = "g1"
                sigla = {"mc": "Marco Conceptual"}.get(k) or (pref.upper() + (" " if pref != "sic" else "-") + k.split("-")[1])
                nombre = "Marco Conceptual para la Información Financiera" if k == "mc" else n["sub"].rstrip("0123456789").strip()
            elif pref == "pymes":
                marco = "g2"
                sigla = f"Sección {k.split('-')[1]}"
                nombre = re.sub(r"^Secci[óo]n \d+\s*", "", n["titulo"]) + (" " + n["sub"] if k == "pymes-6" else "")
            elif pref == "micro":
                marco = "g3"
                sigla = f"Capítulo {k.split('-')[1].upper()}"
                nombre = frase(re.sub(r"^CAP[ÍI]TULO [IVXL]+\.\s*", "", n["titulo"]) + (" " + n["sub"] if k == "micro-xv" else ""))
            else:
                marco = "ase"
                sigla = SIGLA_ASE.get(pref, "") + (" " + k.split("-")[1] if pref in SIGLA_ASE else "")
                if pref == "etica":
                    sigla = "Código de Ética " + k.split("-")[1].upper()
                if k == "marco-aseguramiento":
                    sigla = "Marco de aseguramiento"
                nombre = NIA_NOMBRES.get(k, frase(n["titulo"]))
            nombre = NOMBRES_FIX.get(k, nombre)
            estado, nota, reemplazo = "v", "", None
            if k in NOTAS_G1:
                estado, nota, reemplazo = NOTAS_G1[k]
            mods = [d for d, normas in G1_MOD.items() if k in normas] + (["d1271-2024", "d217-2026"] if k == "niif-4" else [])
            if marco == "g1":
                base = ["d2784-2012", "d2420-2015", "d2483-2018", "d2270-2019"]
            elif marco == "g2":
                base = ["d3022-2013", "d2420-2015", "d2496-2015", "d2483-2018"] + (["d701-2026"] if k == "pymes-29" else [])
            elif marco == "g3":
                base = ["d2706-2012", "d2420-2015"] + (["d1670-2021"] if k == "micro-i" else [])
            else:
                base = ["d302-2015", "d2420-2015", "d2132-2016", "d2170-2017", "d2270-2019"]
            posteriores = [APLICA[d] for d in mods if d in APLICA]
            if marco == "g2" and k == "pymes-29":
                posteriores.append(APLICA["d701-2026"])
            if posteriores:
                base_txt = {"g1": "Texto compilado en el anexo técnico 1-2019 (Decreto 2270 de 2019)",
                            "g2": "Texto compilado en el anexo técnico No. 2 (Decreto 2483 de 2018)"}.get(marco, "Texto compilado")
                nota = (nota + " " if nota else "") + f"{base_txt}; modificaciones posteriores: " + "; ".join(posteriores) + "."
            out[k] = {"sigla": sigla, "nombre": nombre, "marco": marco, "estado": estado, "nota": nota, "reemplazo": reemplazo,
                      "decretos": base + mods, "comp": comp, "pag": n["pag"]}
    for k, v in EXTRA_G1.items():
        out[k] = {"marco": "g1", "decretos": [], "reemplazo": None, **v}
    for k, v in OTRAS_NORMAS.items():
        out[k] = {"decretos": [], "reemplazo": None, **v}
    return out


import re  # noqa: E402  (usado en construir)
