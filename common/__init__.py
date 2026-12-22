"""
Code shared by more than one app: helper functions, and later things like
base permissions, pagination or mixins.

Rules for this package:
- nothing that belongs to a single app (put that in the app)
- no models or URLs: it is not a Django app
- no calls to outside services (those belong in services/)
"""
