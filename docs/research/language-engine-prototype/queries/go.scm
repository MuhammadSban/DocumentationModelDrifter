; reads Go structs, functions, methods by their receiver, parameters and imports; interfaces are not read
(import_spec path: (interpreted_string_literal (interpreted_string_literal_content) @import))
(type_spec name: (type_identifier) @name type: (struct_type)) @def.class
(function_declaration name: (identifier) @name) @def.function
(method_declaration receiver: (parameter_list (parameter_declaration type: [(type_identifier) @owner (generic_type type: (type_identifier) @owner) (pointer_type [(type_identifier) @owner (generic_type type: (type_identifier) @owner)])])) name: (field_identifier) @name) @def.function
([(function_declaration parameters: (parameter_list (parameter_declaration name: (identifier) @param))) (method_declaration parameters: (parameter_list (parameter_declaration name: (identifier) @param)))] @def.function)
