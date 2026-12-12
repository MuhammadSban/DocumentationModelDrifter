; Captures named definitions, base names and literal includes.

[(class_declaration name: (name) @name)
 (interface_declaration name: (name) @name)] @def.class

[(class_declaration (base_clause [(name) (qualified_name) (relative_name)] @base))
 (interface_declaration (base_clause [(name) (qualified_name) (relative_name)] @base))] @def.class

[(class_declaration name: (name) @owner
    body: (declaration_list (method_declaration name: (name) @name) @def.function))
 (interface_declaration name: (name) @owner
    body: (declaration_list (method_declaration name: (name) @name) @def.function))]

(function_definition name: (name) @name) @def.function

[(function_definition parameters: (formal_parameters
    [(simple_parameter name: (variable_name) @param)
     (variadic_parameter name: (variable_name) @param)]))
 (method_declaration parameters: (formal_parameters
    [(simple_parameter name: (variable_name) @param)
     (variadic_parameter name: (variable_name) @param)]))] @def.function

[(include_expression [(string . (string_content) @import .)
                      (encapsed_string . (string_content) @import .)])
 (include_once_expression [(string . (string_content) @import .)
                           (encapsed_string . (string_content) @import .)])
 (require_expression [(string . (string_content) @import .)
                      (encapsed_string . (string_content) @import .)])
 (require_once_expression [(string . (string_content) @import .)
                           (encapsed_string . (string_content) @import .)])]
