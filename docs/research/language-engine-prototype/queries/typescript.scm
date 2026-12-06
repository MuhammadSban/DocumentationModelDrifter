; reads TypeScript classes, interfaces, functions, methods, method signatures, parameters, extends and imports
(import_statement source: (string (string_fragment) @import))
(class_declaration name: (type_identifier) @name) @def.class
(class_declaration (class_heritage (extends_clause value: (identifier) @inherits))) @def.class
(interface_declaration name: (type_identifier) @name) @def.class
(function_declaration "async"? @async name: (identifier) @name) @def.function
(method_definition "async"? @async name: (property_identifier) @name) @def.function
(method_signature name: (property_identifier) @name) @def.function
([(function_declaration parameters: (formal_parameters [(required_parameter pattern: (identifier) @param) (optional_parameter pattern: (identifier) @param)])) (method_definition parameters: (formal_parameters [(required_parameter pattern: (identifier) @param) (optional_parameter pattern: (identifier) @param)])) (method_signature parameters: (formal_parameters [(required_parameter pattern: (identifier) @param) (optional_parameter pattern: (identifier) @param)]))] @def.function)
([(function_declaration parameters: (formal_parameters [(required_parameter type: (type_annotation (_) @param.type)) (optional_parameter type: (type_annotation (_) @param.type))])) (method_definition parameters: (formal_parameters [(required_parameter type: (type_annotation (_) @param.type)) (optional_parameter type: (type_annotation (_) @param.type))])) (method_signature parameters: (formal_parameters [(required_parameter type: (type_annotation (_) @param.type)) (optional_parameter type: (type_annotation (_) @param.type))]))] @def.function)
