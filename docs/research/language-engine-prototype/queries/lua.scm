; reads Lua functions, with Order.x and Order:x as methods of Order, parameters and require
(function_call name: (identifier) @_call arguments: (arguments (string content: (string_content) @import)) (#eq? @_call "require"))
(function_declaration name: (identifier) @name) @def.function
(function_declaration name: (dot_index_expression table: (identifier) @owner field: (identifier) @name)) @def.function
(function_declaration name: (method_index_expression table: (identifier) @owner method: (identifier) @name)) @def.function
(function_declaration parameters: (parameters name: (identifier) @param)) @def.function
