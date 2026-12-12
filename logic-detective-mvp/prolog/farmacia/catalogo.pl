:- encoding(utf8).
% catalogo.pl - Catalogo farmaceutico (19 medicamentos e interacciones)

:- discontiguous medicamento/8.
:- discontiguous interaccion_farmaco/4.

% 1. Paracetamol (analgesico / antipiretico)
medicamento(paracetamol,
            'Paracetamol',
            acetaminofen,
            analgesico_antipiretico,
            [dengue, influenza, covid_19, faringitis_bacteriana, resfriado_comun, sinusitis, bronquitis],
            [insuficiencia_hepatica_severa],
            [],
            '500 mg cada 6-8 horas vía oral (máximo 3 g/día)').

% 2. Ibuprofeno (AINE)
medicamento(ibuprofeno,
            'Ibuprofeno',
            ibuprofeno,
            aine,
            [influenza, covid_19, faringitis_bacteriana, resfriado_comun, sinusitis, bronquitis],
            [dengue, gastritis, gastritis_leve, ulcera_peptica, hipertension_arterial, insuficiencia_renal],
            [embarazo_prohibido, edad_min(6)],
            '400 mg cada 8 horas con alimentos').

% 3. Aspirina (AINE / antiagregante)
medicamento(aspirina,
            'Ácido acetilsalicílico (Aspirina)',
            acido_acetilsalicilico,
            aine,
            [faringitis_bacteriana, resfriado_comun],
            [dengue, gastritis, gastritis_leve, ulcera_peptica, trastorno_coagulacion],
            [embarazo_prohibido, edad_min(18)],
            '500 mg cada 8 horas vía oral').

% 4. Naproxeno (AINE)
medicamento(naproxeno,
            'Naproxeno',
            naproxeno,
            aine,
            [influenza, faringitis_bacteriana, sinusitis, bronquitis],
            [dengue, gastritis, gastritis_leve, hipertension_arterial],
            [embarazo_prohibido, edad_min(12)],
            '250-500 mg cada 12 horas vía oral').

% 5. Oseltamivir (Antiviral)
medicamento(oseltamivir,
            'Oseltamivir',
            oseltamivir,
            antiviral,
            [influenza],
            [insuficiencia_renal_severa],
            [edad_min(1)],
            '75 mg cada 12 horas por 5 días').

% 6. Amoxicilina (Penicilina / betalactamico)
medicamento(amoxicilina,
            'Amoxicilina',
            amoxicilina,
            penicilina,
            [faringitis_bacteriana, sinusitis, bronquitis],
            [mononucleosis],
            [],
            '500 mg cada 8 horas por 7-10 días').

% 7. Amoxicilina + Acido Clavulanico
medicamento(amoxicilina_clavulanato,
            'Amoxicilina / Ácido Clavulánico',
            amoxicilina_clavulanico,
            penicilina,
            [sinusitis, bronquitis, faringitis_bacteriana],
            [hepatopatia_colestasica_previa],
            [],
            '875/125 mg cada 12 horas por 7-10 días').

% 8. Azitromicina (Macrolido - alternativa segura en alergia a penicilina)
medicamento(azitromicina,
            'Azitromicina',
            azitromicina,
            macrolido,
            [faringitis_bacteriana, sinusitis, bronquitis],
            [prolongacion_qt],
            [],
            '500 mg una vez al día por 3-5 días').

% 9. Claritromicina (Macrolido)
medicamento(claritromicina,
            'Claritromicina',
            claritromicina,
            macrolido,
            [sinusitis, bronquitis, faringitis_bacteriana],
            [arritmia_ventricular],
            [embarazo_prohibido],
            '500 mg cada 12 horas por 7 días').

% 10. Doxiciclina (Tetraciclina)
medicamento(doxiciclina,
            'Doxiciclina',
            doxiciclina,
            tetraciclina,
            [sinusitis, bronquitis],
            [insuficiencia_hepatica_severa],
            [embarazo_prohibido, edad_min(8)],
            '100 mg cada 12 horas por 7 días').

% 11. Sales de Rehidratacion Oral
medicamento(sales_rehidratacion_oral,
            'Sales de Rehidratación Oral',
            electrolitos_orales,
            rehidratante,
            [gastroenteritis_viral, intoxicacion_alimentaria, amebiasis, dengue],
            [],
            [],
            '200-400 mL después de cada evacuación líquida').

% 12. Metronidazol (Nitroimidazol)
medicamento(metronidazol,
            'Metronidazol',
            metronidazol,
            nitroimidazol,
            [amebiasis],
            [alcoholismo_activo, hepatopatia_severa],
            [embarazo_prohibido],
            '500-750 mg cada 8 horas por 7-10 días').

% 13. Tinidazol (Nitroimidazol)
medicamento(tinidazol,
            'Tinidazol',
            tinidazol,
            nitroimidazol,
            [amebiasis],
            [discrasia_sanguinea],
            [embarazo_prohibido],
            '2 g dosis única diaria por 3 días').

% 14. Nitazoxanida (Tiazolida - alternativa a nitroimidazoles)
medicamento(nitazoxanida,
            'Nitazoxanida',
            nitazoxanida,
            tiazolida,
            [amebiasis, gastroenteritis_viral],
            [hipersensibilidad_tiazolidas],
            [edad_min(1)],
            '500 mg cada 12 horas por 3 días con alimentos').

% 15. Omeprazol (Inhibidor de bomba de protones)
medicamento(omeprazol,
            'Omeprazol',
            omeprazol,
            ibp,
            [gastritis],
            [],
            [],
            '20 mg una vez al día antes del desayuno').

% 16. Famotidina (Antagonista H2 - alternativa sin interaccion IBP)
medicamento(famotidina,
            'Famotidina',
            famotidina,
            antagonista_h2,
            [gastritis],
            [],
            [],
            '20 mg cada 12 horas vía oral').

% 17. Loratadina (Antihistaminico)
medicamento(loratadina,
            'Loratadina',
            loratadina,
            antihistaminico,
            [rinitis_alergica, resfriado_comun],
            [],
            [edad_min(2)],
            '10 mg una vez al día vía oral').

% 18. Pseudoefedrina (Descongestivo simpaticomimetico)
medicamento(pseudoefedrina,
            'Pseudoefedrina',
            pseudoefedrina,
            descongestivo,
            [resfriado_comun, rinitis_alergica, sinusitis],
            [hipertension_arterial, cardiopatia_isquemica, hipertiroidismo],
            [embarazo_prohibido, edad_min(12)],
            '60 mg cada 6 horas vía oral').

% 19. Solucion Salina Nasal (Soporte sintomatico seguro)
medicamento(solucion_salina_nasal,
            'Solución Salina Nasal 0.9%',
            cloruro_sodio_nasal,
            lavado_nasal,
            [resfriado_comun, rinitis_alergica, sinusitis],
            [],
            [],
            '2 aplicaciones en cada fosa nasal cada 6-8 horas').

% --- Interacciones farmacologicas conocidas ---
interaccion_farmaco(aine, warfarina, grave,
                    'Los AINEs potencian el riesgo de hemorragia grave en pacientes anticoagulados con warfarina.').
interaccion_farmaco(aine, losartan, moderada,
                    'Los AINEs reducen el efecto antihipertensivo de losartán y aumentan riesgo renal.').
interaccion_farmaco(metronidazol, warfarina, grave,
                    'Metronidazol inhibe el metabolismo de warfarina aumentando riesgo hemorrágico.').
interaccion_farmaco(claritromicina, warfarina, grave,
                    'Claritromicina potencia el efecto anticoagulante de warfarina.').
interaccion_farmaco(pseudoefedrina, losartan, moderada,
                    'Pseudoefedrina antagoniza el control antihipertensivo de losartán.').
interaccion_farmaco(omeprazol, clopidogrel, grave,
                    'Omeprazol reduce la activación de clopidogrel.').
interaccion_farmaco(aspirina, warfarina, grave,
                    'Combinación de antiagregante y anticoagulante eleva severamente el riesgo de sangrado.').
