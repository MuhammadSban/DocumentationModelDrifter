; Captures declarations, constant superclasses and literal relative imports.

[(class name: [(constant) (scope_resolution)] @name)
 (module name: [(constant) (scope_resolution)] @name)] @def.class

(class superclass: (superclass [(constant) (scope_resolution)] @base)) @def.class

[(method name: (_) @name)
 (singleton_method name: (_) @name)] @def.function

((call !receiver method: (identifier) @_call
    arguments: (argument_list . (string . (string_content) @import .) .))
  (#eq? @_call "require_relative"))
