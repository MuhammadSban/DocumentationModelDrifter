; reads Python classes, functions, parameters with their markers, decorators and imports
(class_definition name: (identifier) @name) @def.class
(class_definition superclasses: (argument_list [(identifier) (attribute)] @inherits)) @def.class
(function_definition "async"? @async name: (identifier) @name) @def.function
(function_definition parameters: (parameters [(identifier) @param (list_splat_pattern) @param (dictionary_splat_pattern) @param (positional_separator) @param (keyword_separator) @param (default_parameter name: (_) @param) (typed_default_parameter name: (_) @param) (typed_parameter . (_) @param)]))
(decorated_definition (decorator (call function: (_) @decorator)) definition: (function_definition) @def.function)
(decorated_definition (decorator [(identifier) (attribute)] @decorator) definition: (function_definition) @def.function)
[(import_statement name: (dotted_name) @import) (import_statement name: (aliased_import name: (dotted_name) @import alias: (identifier) @import.alias))]
[(import_from_statement module_name: (_) @import name: (dotted_name) @import.name) (import_from_statement module_name: (_) @import name: (aliased_import name: (dotted_name) @import.name alias: (identifier) @import.alias)) (import_from_statement module_name: (_) @import (wildcard_import) @import.name)]
