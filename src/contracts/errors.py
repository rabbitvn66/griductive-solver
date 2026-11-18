"""ProjectError và các exception con.

Owner: TV4 (tạo skeleton, cả nhóm review)
"""


class ProjectError(Exception):
    pass


class SchemaValidationError(ProjectError):
    pass


class CNFEncodingError(ProjectError):
    pass


class InconsistentKBError(ProjectError):
    pass


class InvalidActionError(ProjectError):
    pass


class PuzzleValidationError(ProjectError):
    pass
