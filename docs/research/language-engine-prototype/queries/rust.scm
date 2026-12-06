; reads Rust structs, traits, functions, methods by their impl, parameters and use
(use_declaration argument: (_) @import)
(struct_item name: (type_identifier) @name) @def.class
(trait_item name: (type_identifier) @name) @def.class
(function_item name: (identifier) @name) @def.function
(function_item (function_modifiers "async" @async)) @def.function
(function_signature_item name: (identifier) @name) @def.function
(impl_item type: [(type_identifier) @owner (generic_type type: (type_identifier) @owner)] body: (declaration_list (function_item) @def.function))
(parameters (self_parameter (self) @param))
(parameters (parameter pattern: (identifier) @param))
(impl_item trait: (_) @trait body: (declaration_list (function_item) @def.function))
