; Captures named functions, table methods and literal require calls.

(function_declaration
  name: [(identifier) (dot_index_expression) (method_index_expression)] @name) @def.function

(assignment_statement
  (variable_list . name: [(identifier) (dot_index_expression)] @name .)
  (expression_list . value: (function_definition) @def.function .))

((function_call name: (identifier) @_call
    arguments: (arguments . (string content: (string_content) @import) .))
  (#eq? @_call "require"))
