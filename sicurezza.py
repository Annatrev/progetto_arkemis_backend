from pwdlib import PasswordHash

# --- le password ---

calcolatore = PasswordHash.recommended()


def calcola_hash(password: str) -> str:
    return calcolatore.hash(password)


def password_giusta(password: str, impronta: str) -> bool:
    return calcolatore.verify(password, impronta)
