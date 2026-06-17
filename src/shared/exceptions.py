class EdgeOptimizerError(Exception):
    pass


class ScraperError(EdgeOptimizerError):
    pass


class POSConnectorError(EdgeOptimizerError):
    pass


class WeatherConnectorError(EdgeOptimizerError):
    pass


class IndexError(EdgeOptimizerError):
    pass


class IndexNotReadyError(IndexError):
    pass


class IndexQueryError(IndexError):
    pass


class SandboxError(EdgeOptimizerError):
    pass


class SandboxTimeoutError(SandboxError):
    pass


class SandboxExecutionError(SandboxError):
    pass


class SandboxValidationError(SandboxError):
    pass


class OrchestrationError(EdgeOptimizerError):
    pass


class DispatchError(EdgeOptimizerError):
    pass
