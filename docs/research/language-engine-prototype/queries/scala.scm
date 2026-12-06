; reads Scala classes, objects, traits, functions, parameters, extended types and imports
(import_declaration . (identifier) @import ("." (identifier) @import)*)
(class_definition name: (identifier) @name) @def.class
(class_definition extend: (extends_clause (type_identifier) @inherits)) @def.class
(object_definition name: (identifier) @name) @def.class
(trait_definition name: (identifier) @name) @def.class
(function_definition name: (identifier) @name) @def.function
(function_declaration name: (identifier) @name) @def.function
(parameters (parameter name: (identifier) @param))
(parameters (parameter type: (_) @param.type))
