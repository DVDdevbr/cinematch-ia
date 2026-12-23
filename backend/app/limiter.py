from slowapi import Limiter
from slowapi.util import get_remote_address

# Limites por endereço IP. Para a implantação acadêmica, o armazenamento
# em memória é suficiente; em múltiplas instâncias, use Redis compartilhado.
limiter = Limiter(key_func=get_remote_address, default_limits=[])
