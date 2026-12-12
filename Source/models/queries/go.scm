; Captures top-level structs, functions and receiver methods.
(source_file
  (type_declaration
    (type_spec name: (type_identifier) @name type: (struct_type)) @def.class))

(source_file
  (function_declaration name: (identifier) @name) @def.function)

(source_file
  (method_declaration
    receiver: (parameter_list (parameter_declaration
      type: [(type_identifier) @owner
             (generic_type type: (type_identifier) @owner)
             (pointer_type [(type_identifier) @owner
                            (generic_type type: (type_identifier) @owner)])]))
    name: (field_identifier) @name) @def.function)

(source_file
  [(function_declaration parameters: (parameter_list
      [(parameter_declaration name: (identifier) @param)
       (variadic_parameter_declaration name: (identifier) @param)]))
   (method_declaration parameters: (parameter_list
      [(parameter_declaration name: (identifier) @param)
       (variadic_parameter_declaration name: (identifier) @param)]))] @def.function)
