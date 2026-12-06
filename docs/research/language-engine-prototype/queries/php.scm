; reads PHP classes, interfaces, functions, methods, parameters, base classes and require_once
(require_once_expression (string (string_content) @import))
(class_declaration name: (name) @name) @def.class
(class_declaration (base_clause (name) @inherits)) @def.class
(interface_declaration name: (name) @name) @def.class
(function_definition name: (name) @name) @def.function
(method_declaration name: (name) @name) @def.function
(function_definition parameters: (formal_parameters (simple_parameter name: (variable_name) @param))) @def.function
(method_declaration parameters: (formal_parameters (simple_parameter name: (variable_name) @param))) @def.function
