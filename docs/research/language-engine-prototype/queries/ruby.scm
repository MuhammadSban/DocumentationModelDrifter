; reads Ruby classes, modules, methods, def self.x, parameters, superclasses and require_relative
(call method: (identifier) @_call arguments: (argument_list (string (string_content) @import)) (#eq? @_call "require_relative"))
(class name: (constant) @name superclass: (superclass (constant) @inherits)?) @def.class
(module name: (constant) @name) @def.class
(method name: (identifier) @name) @def.function
(singleton_method name: (identifier) @name) @def.function
(method_parameters (identifier) @param)
