"""
Wrappers around outside (third-party) services: file storage, email, payments, SMS...

Apps call these instead of the provider's library directly, so changing provider
(for example local disk -> Amazon S3) means changing settings, not every app.
"""
