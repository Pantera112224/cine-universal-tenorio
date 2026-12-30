class ApiError(Exception):
    """Error que se muestra tal cual a la persona que usa la página."""

    def __init__(self, message, status=400, field=None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.field = field
