# 1.9: la prima volta, subito dopo il nome (e il PIN), l'app chiede «Di cosa ti occupi?».
# Le prove che entrano davvero (senza i dati di esempio) la superano qui, come farebbe una persona: «Di tutto» → «Entra».
def di_tutto(pg, attesa=500):
    b = pg.locator('[data-action=compiti-salva][data-inizio="1"]')
    if b.count():
        b.click(); pg.wait_for_timeout(attesa)
        return True
    return False
