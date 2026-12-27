"""Il nome mostrato allo studente, in un punto solo: cambia NOME e cambia dappertutto (interfaccia, messaggi, installatori, Release, sito).

Non cambiano MAI con il nome, perché servono a ritrovare materie e progressi di chi ha già il programma: la cartella dei dati `~/VivaVoce`
(vv/store.py), il formato e l'estensione `.vivavoce` dei pacchetti, `VivaVoce.exe`, l'AppId in packaging/windows/VivaVoce.iss e il
bundle_identifier in packaging/vivavoce.spec. Lo controlla tests/test_nome.py.
"""
NOME = "Viva voce"
