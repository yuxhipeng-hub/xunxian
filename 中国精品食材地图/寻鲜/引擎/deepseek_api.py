"""Compatibility adapter for old scripts. The desktop never auto-loads keys."""
import os
from providers import ApiError, NoRedirect, Gateway, ROLES, validate_profile


def load_key():
    return os.environ.get('DEEPSEEK_API_KEY','').strip()


class DeepSeek(Gateway):
    def __init__(self, key):
        binding=validate_profile(dict(kind='deepseek',label='DeepSeek',model='deepseek-flash',key=key))
        super().__init__({r:binding for r in ROLES})
